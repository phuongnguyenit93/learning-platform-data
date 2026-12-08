# Mức phụ thuộc (coupling) và tác động tới phạm vi thay đổi

Một yêu cầu nhỏ đôi khi khiến lập trình viên phải sửa hàng loạt lớp, cập nhật nhiều test và triển khai nhiều dịch vụ cùng lúc. Ngược lại, có những thay đổi khá lớn về công nghệ nhưng chỉ cần chỉnh một thành phần. Sự khác biệt thường nằm ở **cách các thành phần phụ thuộc vào nhau**: chúng biết bao nhiêu chi tiết của nhau, cùng chia sẻ những giả định gì và hợp đồng giữa chúng ổn định đến đâu.

Bài học thuộc chương **Nền tảng thiết kế** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, tập trung vào cách hiểu **coupling (mức phụ thuộc)** để phát hiện rủi ro trách nhiệm và khả năng bảo trì. Đây là nền tảng để chẩn đoán **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery** bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring thích hợp thay vì sửa mã một cách máy móc.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích coupling là gì, phân biệt **phụ thuộc về cấu trúc**, **phụ thuộc về ngữ nghĩa** và **phụ thuộc khi vận hành**.
- Dự đoán yêu cầu thay đổi nào sẽ lan qua nhiều thành phần và vì sao.
- Nhận diện phụ thuộc cần thiết giữa các nghiệp vụ với phụ thuộc do rò rỉ chi tiết triển khai, dữ liệu chung hoặc thứ tự gọi ẩn.
- Đọc đồ thị phụ thuộc và lịch sử thay đổi để **đặt giả thuyết** về phạm vi tác động; hiểu giới hạn của các chỉ số fan-in, fan-out, Ca, Ce và instability.
- Liên hệ coupling với code smell mà không đánh đồng “phụ thuộc nhiều” với “thiết kế xấu”.
- Chọn refactoring và test để giảm chi phí thay đổi nhưng vẫn giữ được hợp đồng nghiệp vụ.

## 2. Coupling thực chất đo điều gì?

**Coupling** là mức độ một thành phần cần biết, sử dụng hoặc dựa vào thành phần khác để thực hiện trách nhiệm của mình. “Thành phần” có thể là hàm, lớp, package, module, dịch vụ hoặc hệ thống; khi đo phải nêu rõ **cấp độ** đang xét.

Ví dụ:

~~~typescript
function formatPriceVnd(amountVnd: number): string {
  return amountVnd.toLocaleString("vi-VN") + " đ";
}
~~~

Hàm này phụ thuộc vào cách định dạng số của runtime và một hợp đồng đầu vào rõ ràng, nhưng không cần biết database, nhà cung cấp thanh toán hay cấu trúc nội bộ của đơn hàng. Nếu cách lấy đơn hàng đổi, hàm ít có lý do phải sửa.

Trong khi đó:

~~~typescript
function formatOrderShippingFee(order: Order): string {
  return order.checkout.partnerXQuote.rawResponse.fee_vnd
    .toLocaleString("vi-VN") + " đ";
}
~~~

Hàm thứ hai phải biết đường dẫn thuộc tính đi sâu qua `Order`, `checkout`, dữ liệu nhà cung cấp và tên trường `fee_vnd`. Chỉ một thay đổi schema của đối tác cũng có thể làm hỏng phần hiển thị giá. Đây là **dấu hiệu phụ thuộc vào chi tiết không thuộc trách nhiệm của hàm**.

Một cách diễn giải thực dụng:

> Thành phần A có coupling với B khi A phải dựa vào một quyết định, cấu trúc, trạng thái hoặc hành vi của B. Coupling trở thành rủi ro bảo trì khi thay đổi hợp lệ ở B buộc A sửa những chi tiết lẽ ra A không cần biết.

### Coupling và cohesion là hai câu hỏi khác nhau

- **Cohesion (tính gắn kết trách nhiệm)**: những việc bên trong **một** thành phần có phục vụ cùng mục đích hay không?
- **Coupling (mức phụ thuộc)**: các thành phần **với nhau** cần biết chi tiết gì và chịu tác động lẫn nhau như thế nào?

Một lớp có thể rất gắn kết vì chỉ lo tạo đơn, nhưng vẫn coupling cao nếu nó tự hiểu cấu trúc HTTP của năm đối tác. Ngược lại, chia lớp thành hàng chục hàm nhỏ chưa chắc giảm coupling; nếu mọi hàm phải truyền qua mười đối tượng có cấu trúc phức tạp, độ phụ thuộc có thể còn khó theo dõi hơn.

**Mục tiêu thiết kế không phải coupling bằng 0.** Phần mềm phải có các thành phần cộng tác. Mục tiêu là *phụ thuộc có chủ đích, được biểu diễn bằng hợp đồng rõ và tập trung đúng nơi sở hữu trách nhiệm*.

## 3. Tình huống thực tế: đổi API của đối tác vận chuyển

Giả sử nền tảng thương mại điện tử có ba luồng:

1. **Checkout** hỏi phí giao hàng để hiển thị khi khách xem trước đơn.
2. **Fulfillment** tạo vận đơn sau khi đơn đã chốt.
3. **Support** tra cứu trạng thái vận chuyển để trả lời khách.

Hệ thống đang tích hợp dịch vụ giả định `Partner X`. Đối tác chuẩn bị đổi cách đặt tên trường trong JSON và quy tắc mã trạng thái. Đây chủ yếu là **thay đổi kỹ thuật ở ranh giới tích hợp**; chính sách bán hàng và ý nghĩa “đã giao” đối với khách không đổi.

### 3.1. Thiết kế khiến chi tiết đối tác lan khắp hệ thống

~~~typescript
// CheckoutService
const quote = await partnerX.getQuote(shipment);
const fee = quote.fee_vnd;
const etaDays = quote.days_to_deliver;

// FulfillmentService
const booked = await partnerX.createShipment(shipment);
await orders.saveTrackingCode(orderId, booked.partner_tracking_no);

// SupportService
const result = await partnerX.getTracking(trackingCode);
const delivered = result.partner_status === "D_DONE";
~~~

Mỗi service biết trực tiếp tên trường và mã của `Partner X`. Nếu hãng đổi `fee_vnd` thành `shipping_fee`, `partner_tracking_no` thành `tracking_id` và `D_DONE` thành `DELIVERED`, thay đổi rò rỉ vào ba phạm vi nghiệp vụ.

~~~mermaid
flowchart LR
    PX["API Partner X"] -. "Trường và mã trạng thái" .-> C["CheckoutService"]
    PX -. "Trường và mã trạng thái" .-> F["FulfillmentService"]
    PX -. "Trường và mã trạng thái" .-> S["SupportService"]
    C --> Q["Giá ở checkout"]
    F --> O["Mã vận đơn"]
    S --> T["Trạng thái hỗ trợ"]
~~~

Mũi tên chấm thể hiện **phụ thuộc vào chi tiết đối tác**. Khi đổi chi tiết đó, chúng ta phải kiểm tra nhiều điểm dùng và có khả năng sửa nhiều nơi. Vấn đề không nằm ở chỗ ba service đều cần giao tiếp với vận chuyển; vấn đề là **chúng đều hiểu ngôn ngữ riêng của đối tác**.

### 3.2. Thiết kế đặt việc chuyển đổi ở ranh giới

Định nghĩa các khái niệm vận chuyển theo nhu cầu ứng dụng:

~~~typescript
type ShippingRequest = {
  destinationPostalCode: string;
  weightGrams: number;
};

type ShippingQuote = {
  feeVnd: number;
  estimatedDays: number;
};

type ShipmentBooking = {
  trackingCode: string;
};

type ShipmentStatus = "CREATED" | "IN_TRANSIT" | "DELIVERED";

interface ShippingGateway {
  quote(request: ShippingRequest): Promise<ShippingQuote>;
  book(request: ShippingRequest): Promise<ShipmentBooking>;
  status(trackingCode: string): Promise<ShipmentStatus>;
}
~~~

Một adapter chuyển dữ liệu đối tác về hợp đồng của ứng dụng:

~~~typescript
class PartnerXShippingAdapter implements ShippingGateway {
  constructor(private readonly api: PartnerXApi) {}

  async quote(request: ShippingRequest): Promise<ShippingQuote> {
    const raw = await this.api.getQuote({
      postal_code: request.destinationPostalCode,
      grams: request.weightGrams,
    });

    return {
      feeVnd: raw.fee_vnd,
      estimatedDays: raw.days_to_deliver,
    };
  }

  async book(request: ShippingRequest): Promise<ShipmentBooking> {
    const raw = await this.api.createShipment({
      postal_code: request.destinationPostalCode,
      grams: request.weightGrams,
    });

    return { trackingCode: raw.partner_tracking_no };
  }

  async status(trackingCode: string): Promise<ShipmentStatus> {
    const raw = await this.api.getTracking(trackingCode);

    switch (raw.partner_status) {
      case "D_DONE": return "DELIVERED";
      case "D_TRAVEL": return "IN_TRANSIT";
      case "D_NEW": return "CREATED";
      default: throw new Error("Unknown partner status");
    }
  }
}
~~~

Đây là ví dụ minh họa; `PartnerXApi` và các mã trạng thái được giả định, không phải API thật. Trong hệ thống thực, adapter còn cần kiểm tra dữ liệu, mã tiền tệ, lỗi mạng, timeout, retry và khả năng đối tác trả về trạng thái mới. Không nên tự suy diễn trạng thái không biết thành “đã giao”.

Các service nghiệp vụ nhận `ShippingGateway` qua constructor và chỉ hiểu các khái niệm ứng dụng:

~~~typescript
class CheckoutService {
  constructor(private readonly shipping: ShippingGateway) {}

  async previewShipping(request: ShippingRequest): Promise<ShippingQuote> {
    return this.shipping.quote(request);
  }
}

class SupportService {
  constructor(private readonly shipping: ShippingGateway) {}

  async isDelivered(trackingCode: string): Promise<boolean> {
    return (await this.shipping.status(trackingCode)) === "DELIVERED";
  }
}
~~~

Sơ đồ phụ thuộc lúc này:

~~~mermaid
flowchart LR
    C["CheckoutService"] --> G["ShippingGateway"]
    F["FulfillmentService"] --> G
    S["SupportService"] --> G
    X["PartnerXShippingAdapter"] -. "Thực thi" .-> G
    X --> PX["API Partner X"]
~~~

Đổi schema của `Partner X` giờ **thường chỉ đòi sửa adapter** và các test hợp đồng liên quan, miễn là ý nghĩa `ShippingGateway` vẫn đáp ứng nhu cầu ứng dụng. Nếu thay đổi của đối tác thực sự tạo ra khả năng mới mà nghiệp vụ cần sử dụng, hợp đồng và các caller liên quan có thể phải đổi. Một adapter không thể triệt tiêu **thay đổi nghiệp vụ thật**.

### 3.3. So sánh phạm vi tác động

| Thay đổi | Khi service hiểu JSON của đối tác | Khi có ranh giới `ShippingGateway` |
| --- | --- | --- |
| Đối tác đổi tên trường phí | Kiểm tra/sửa mọi nơi đọc trường phí | Chủ yếu sửa mapper trong adapter |
| Đối tác đổi mã trạng thái | Kiểm tra/sửa mọi nơi so sánh mã | Cập nhật ánh xạ trạng thái tại adapter |
| Ứng dụng thêm lựa chọn giao hẹn giờ | Các luồng nghiệp vụ và khả năng đối tác đều phải được đánh giá | Hợp đồng, các luồng liên quan và adapter có thể cùng đổi vì yêu cầu mới |
| Quy tắc miễn phí ship cho hạng thành viên đổi | Nơi sở hữu chính sách giá phải đổi | Adapter có thể không cần đổi nếu hợp đồng dữ liệu vẫn đủ |

Bảng trên là **dự đoán dựa trên thiết kế**; kết luận phạm vi thực tế cần được xác minh bằng người gọi, test và khác biệt dữ liệu. Trên thực tế, thay đổi JSON đôi khi còn ảnh hưởng lưu trữ dữ liệu thô hoặc observability; những phần này cũng phải có hợp đồng sở hữu rõ.

## 4. Coupling tồn tại ở nhiều lớp, kể cả khi không có lời gọi trực tiếp

Một call graph chỉ cho thấy một phần phụ thuộc. Khi chẩn đoán, xét ít nhất các chiều sau:

| Chiều phụ thuộc | Ví dụ | Nguy cơ lan truyền khi thay đổi |
| --- | --- | --- |
| **Cấu trúc / compile-time** | `OrderService` import lớp và gọi phương thức cụ thể của `PartnerXClient` | Đổi signature, kiểu trả về hoặc vị trí lớp buộc caller cập nhật |
| **Ngữ nghĩa / hợp đồng nghiệp vụ** | “`subtotal` là tổng sau khuyến mãi” nhưng không được diễn đạt trong tên hoặc contract | Một bên đổi cách tính làm bên kia hiểu sai dù mã vẫn compile |
| **Dữ liệu / schema** | Nhiều module đọc trực tiếp trường JSON, bảng chung, enum trong database | Đổi schema ảnh hưởng producer, consumer, migration và báo cáo |
| **Trạng thái chia sẻ** | Hai service cùng ghi một cache key hoặc biến toàn cục | Thứ tự cập nhật hoặc cách invalidation đổi có thể tạo lỗi khó tái hiện |
| **Thời gian / thứ tự** | Phải gọi `reserveStock` trước `capturePayment`, nhưng API không nói rõ | Đổi trình tự có thể phá tính đúng đắn dù chữ ký hàm giữ nguyên |
| **Vận hành / triển khai** | Hai service cần deploy đồng thời vì message schema không tương thích | Thay đổi của một service gây yêu cầu phối hợp phát hành |
| **Hành vi lỗi / retry** | Consumer tin producer luôn phát một lần, trong khi nền tảng có thể phát lại | Đổi cách retry làm phát sinh xử lý trùng |

### Phụ thuộc hiển thị và phụ thuộc ẩn

Phụ thuộc được hiển thị qua interface, kiểu dữ liệu, constructor và schema công khai thường **dễ kiểm soát hơn** giả định nằm trong comment hoặc trí nhớ của một nhóm. Nhưng “có interface” không tự làm coupling thấp: interface chứa hàng chục chi tiết riêng của nhà cung cấp vẫn buộc nhiều caller biết về nhà cung cấp.

Một dependency tĩnh có thể biến mất khỏi sơ đồ import nhưng còn nguyên dưới dạng **chuỗi sự kiện**, key cache, tên trường JSON, quy ước mã lỗi hoặc cấu hình. Vì vậy, không nên suy ra “không import nhau” đồng nghĩa “không phụ thuộc nhau”.

## 5. Những dạng coupling thường gặp khi đọc mã

Các thuật ngữ dưới đây xuất phát từ những phân loại coupling truyền thống và thực hành thiết kế hiện đại. Tên gọi và cách xếp hạng có thể khác nhau giữa tài liệu; quan trọng là cơ chế phụ thuộc và hậu quả khi sửa.

| Dạng | Minh họa | Câu hỏi chẩn đoán |
| --- | --- | --- |
| **Data coupling** | Truyền `weightGrams`, `postalCode` qua tham số có nghĩa rõ | Hợp đồng dữ liệu có ổn định và đúng nhu cầu không? |
| **Stamp coupling** | Truyền cả `Order` chỉ để lấy `postalCode` | Caller có cần biết cấu trúc sâu hoặc nhận nhiều dữ liệu không liên quan? |
| **Control coupling** | Gọi `processOrder(order, true, false)` để điều khiển nhánh nội bộ | Một bên có đang chọn từng bước bên trong của bên kia? |
| **Common coupling** | Nhiều module đọc/ghi biến cấu hình mutable hoặc trạng thái dùng chung | Ai chịu trách nhiệm thứ tự ghi, đồng bộ và thay đổi schema? |
| **Content coupling** | Thành phần sửa trực tiếp dữ liệu nội bộ của thành phần khác hoặc phụ thuộc vào chi tiết triển khai riêng | Một thay đổi nội bộ có làm caller gãy không? |
| **Temporal coupling** | Phải gọi `initialize`, rồi `load`, sau đó `execute` | Thứ tự bắt buộc có được đảm bảo bằng API/state machine không? |
| **Coupling qua contract/sự kiện** | Consumer đọc event `ShipmentDelivered` | Có quản lý phiên bản, idempotency và tính tương thích của message không? |

Không thể kết luận “truyền nguyên đối tượng luôn xấu” hay “event luôn ít phụ thuộc hơn lời gọi trực tiếp”. Ví dụ, truyền một `ShippingRequest` nhỏ, bất biến, có ý nghĩa trong domain là hợp đồng tốt; truyền đối tượng `Order` có 80 thuộc tính rồi gọi xuyên qua các trường nội bộ thường gây phụ thuộc không cần thiết.

Đặc biệt, **control coupling** cần phân biệt với một lựa chọn nghiệp vụ được biểu diễn rõ. `calculateFee({ deliveryType: "EXPRESS" })` là dữ liệu domain có ý nghĩa. `doWork(true, false, 3)` để bật/tắt các nhánh ẩn lại là tín hiệu API khó hiểu.

## 6. Từ coupling đến “phạm vi thay đổi” (change impact)

**Phạm vi thay đổi** là tập thành phần, dữ liệu, hợp đồng và kiểm thử phải xem xét khi thực hiện một yêu cầu. Nên tách ba tập:

1. **Phải sửa**: nơi thực sự đổi hành vi hoặc cấu trúc.
2. **Phải kiểm tra**: nơi có thể bị ảnh hưởng và cần test/review, dù không phải sửa mã.
3. **Phải phối hợp**: dịch vụ, team, dữ liệu và phiên bản cần điều phối phát hành hoặc migration.

Ba tập có thể chồng nhau nhưng **không đồng nhất**. Một thay đổi trong interface dùng chung có thể chỉ sửa hai file code nhưng phải chạy test cho hàng chục consumer. Ngược lại, một thay đổi UI có thể sửa nhiều file trình bày nhưng không tạo ra coupling nghiệp vụ đáng lo.

### 6.1. Đồ thị phụ thuộc cho thấy đường lan truyền có thể xảy ra

Giả sử A gọi B, B gọi C:

~~~mermaid
flowchart LR
    A["Checkout UI"] --> B["Checkout API"]
    B --> C["Pricing Policy"]
    C --> D["Tax Rules"]
~~~

- Nếu **Tax Rules** đổi thuật toán nội bộ nhưng vẫn giữ nghĩa của hợp đồng, A và B có thể không sửa.
- Nếu **Tax Rules** đổi kiểu dữ liệu hoặc cách hiểu “giá đã gồm thuế”, thay đổi có thể lan qua C, B và tới A.
- Nếu A cần hiển thị thêm thông tin mới, dù API cũ vẫn chạy, A và B có thể đổi vì **yêu cầu mới**, không nhất thiết vì thiết kế coupling kém.

Đồ thị import/call giúp tìm **những nơi có khả năng chịu tác động**, không tự chứng minh những nơi ấy buộc sửa. Ranh giới hợp đồng và ngữ nghĩa mới quyết định đường lan truyền thực tế.

### 6.2. Một thay đổi, nhiều nguyên nhân khiến phải sửa cùng nhau

Hãy đặt câu hỏi cho từng cạnh phụ thuộc: “Nếu thành phần bên kia thay đổi trong phạm vi trách nhiệm của nó, cạnh này có cần thay đổi theo không?”

| Nguyên nhân | Ví dụ | Hướng cải thiện |
| --- | --- | --- |
| **Rò rỉ chi tiết tích hợp** | Mọi service biết `partner_status` | Dịch JSON/mã bên ngoài tại adapter |
| **Chính sách nghiệp vụ nhân bản** | Ba service chứa cùng điều kiện giảm phí | Xác minh cùng ngữ nghĩa rồi tập trung rule |
| **Đối tượng quá rộng** | Caller chạm sâu `order.customer.membership.level` | Tạo contract/operation có tên đúng trách nhiệm |
| **Trạng thái hoặc trình tự ẩn** | Order flow phải tự nhớ gọi lock, update, unlock | Đóng gói quy trình, biểu diễn invariant và giao dịch |
| **Contract không tương thích phiên bản** | Consumer cũ không đọc được event mới | Thiết kế tương thích, versioning và rollout hợp lý |

Ở đây, “giảm phạm vi thay đổi” thường nghĩa là **chặn đường lan truyền của những thay đổi hợp lệ**, không đơn thuần giảm số lượng cạnh trong sơ đồ.

## 7. Đo coupling và phạm vi thay đổi như thế nào?

Không có một chỉ số duy nhất đo được mọi chiều coupling. Nên kết hợp bằng chứng ở cấp mã, kiến trúc, lịch sử thay đổi và hành vi thực thi.

### 7.1. Fan-out và fan-in

- **Fan-out**: số phụ thuộc đi ra từ một thành phần. Ví dụ `CheckoutService` gọi chính sách giá, tồn kho, thanh toán và lưu đơn. Giá trị cao có thể hợp lý với một thành phần điều phối.
- **Fan-in**: số thành phần khác phụ thuộc vào một thành phần. Ví dụ nhiều use case sử dụng `Money` hoặc `ShippingGateway`. Giá trị cao cho biết thay đổi contract cần cẩn trọng; đồng thời có thể chứng minh abstraction đó hữu ích.

Hãy xác định **đếm theo loại gì**: lớp, package, hàm, endpoint hay dịch vụ; và chỉ đếm phụ thuộc trực tiếp hay cả phụ thuộc bắc cầu. Cùng một con số ở hai cấp độ khác nhau không thể so sánh trực tiếp.

### 7.2. Ca, Ce và instability ở cấp package

Trong một cách đo coupling phổ biến ở cấp package/module:

- **Ca (afferent coupling)**: số package khác phụ thuộc **vào** package đang xét.
- **Ce (efferent coupling)**: số package khác mà package đang xét phụ thuộc **ra ngoài**.
- **Instability** được tính theo công thức:

\[
I = \frac{Ce}{Ca + Ce}
\]

Khi `Ca + Ce = 0`, công thức không xác định; không nên tự gán ý nghĩa “ổn định tuyệt đối” cho trường hợp không có cạnh phụ thuộc.

Ví dụ minh họa:

| Package | Ca | Ce | I | Gợi ý cần đọc thêm |
| --- | ---: | ---: | ---: | --- |
| `shipping-domain` | 6 | 1 | 1/7 ≈ 0,14 | Nhiều thành phần dựa vào contract của package; cần thay đổi thận trọng |
| `shipping-partner-x` | 1 | 4 | 4/5 = 0,80 | Package phụ thuộc nhiều vào bên ngoài, nên giữ tác động ở rìa |
| `checkout-application` | 3 | 4 | 4/7 ≈ 0,57 | Điều phối nhiều thành phần; phải xem trách nhiệm cụ thể |

**I thấp không có nghĩa chất lượng cao** và **I cao không có nghĩa thiết kế sai**. Tên “instability” ở đây là thuộc tính cấu trúc của đồ thị phụ thuộc, không phải tỷ lệ lỗi production hay xác suất service bị sập. Số lượng cạnh cũng không phản ánh mức độ thay đổi của ngữ nghĩa, độ ổn định của contract hoặc mức rủi ro nghiệp vụ.

Nếu một package có rất nhiều consumer, ngay cả thay đổi nhỏ trong public API cũng cần kiểm thử tương thích. Nhưng việc package được dùng rộng rãi có thể là kết quả của một abstraction tốt.

### 7.3. Change coupling từ lịch sử Git

**Change coupling** (còn gọi là logical/temporal change coupling trong một số tài liệu) mô tả các file hay thay đổi cùng nhau theo thời gian. Ví dụ, trong một số ticket thay API vận chuyển, `CheckoutService`, `FulfillmentService` và `SupportService` thường phải được chỉnh chung. Đây là manh mối về quy tắc hoặc chi tiết bị phân tán.

Cách điều tra có ích:

1. Chọn nhóm commit hoặc PR liên quan đến **cùng loại yêu cầu**.
2. Liệt kê file thực sự phải sửa vì cùng một quy tắc hoặc hợp đồng.
3. Tách các thay đổi do format, rename, cập nhật dependency hoặc commit gộp nhiều việc.
4. Xem code review, ticket hoặc test để xác nhận **vì sao** các file đổi cùng nhau.
5. So sánh với cấu trúc hiện tại, bởi lịch sử lâu năm có thể không phản ánh kiến trúc mới.

Hai file cùng xuất hiện trong nhiều commit **không chứng minh** chúng coupling sai; có thể chỉ vì cùng một nhóm thường gộp thay đổi vào một PR.

### 7.4. Những tín hiệu khác

| Tín hiệu | Có thể giúp phát hiện | Giới hạn |
| --- | --- | --- |
| Số vị trí gọi một API hoặc đọc một trường raw | Vùng bị ảnh hưởng khi contract đổi | Không cho biết mọi caller có phải sửa không |
| Số mock cần dựng cho một unit test | Hàm/lớp có quá nhiều tương tác | Có thể do orchestration hợp lý hoặc thiết kế test |
| Thời gian sửa, số file sửa trong một loại ticket | Chi phí thay đổi đã phát sinh | Phụ thuộc độ lớn yêu cầu và kỹ năng nhóm |
| Traces/logs và lỗi tích hợp | Đường chạy, phụ thuộc runtime, lỗi cascade | Chỉ phản ánh trường hợp đã quan sát |
| Test coverage | Phần mã có được chạy trong test | Không khẳng định đúng hợp đồng và side effect |
| Số dịch vụ phải deploy đồng thời | Phụ thuộc tương thích vận hành | Còn phụ thuộc quy trình release của tổ chức |

Không dùng một ngưỡng tùy ý kiểu “fan-out trên 5 là xấu” để quyết định refactoring. Hãy hỏi **điều kiện thay đổi nào làm các cạnh phụ thuộc này trở nên tốn kém**.

## 8. Coupling liên quan thế nào tới năm code smell thường gặp?

Coupling có thể tạo ra, khuếch đại hoặc giải thích tác hại của một code smell. Nhưng không thể suy từ một chỉ số coupling rằng một smell chắc chắn tồn tại.

| Code smell | Liên hệ với coupling | Điều cần kiểm chứng trước khi sửa |
| --- | --- | --- |
| **Long Method** | Một phương thức có thể thao tác nhiều hệ thống và dựa vào thứ tự gọi phức tạp | Phương thức chứa nhiều quyết định nghiệp vụ khác nhau hay chỉ điều phối một use case? |
| **Large Class** | Một lớp biết quá nhiều giao thức, schema và chính sách; nhiều loại thay đổi đổ vào cùng một chỗ | Lớp có nhiều **lý do độc lập** để thay đổi hay có một trách nhiệm điều phối rõ ràng? |
| **Duplicate Code** | Một quy tắc bị nhân bản làm các điểm sử dụng phụ thuộc ngầm vào việc phải sửa đồng loạt | Các bản sao có cùng nghĩa, cùng thời điểm hiệu lực và cùng lý do thay đổi không? |
| **Feature Envy** | Một thành phần liên tục đào sâu cấu trúc và dữ liệu của thành phần khác để ra quyết định | Quy tắc thực sự thuộc về ai, có nên chuyển phương thức hoặc tạo policy object? |
| **Shotgun Surgery** | Một thay đổi khái niệm nhỏ lan tới nhiều điểm sửa bắt buộc | Các điểm sửa bắt buộc có cùng lý do và có thể được gom lại không? |

### 8.1. Long Method và coupling qua trình tự

Ví dụ `placeOrder()` gọi xác thực, giữ tồn kho, thu tiền, lưu đơn và phát sự kiện theo thứ tự bắt buộc. Độ dài có thể khiến **temporal coupling** khó nhìn thấy. Khi tách, cần duy trì thứ tự, transaction boundary và compensation/retry; chia nhỏ thành nhiều hàm không tự giải quyết rủi ro.

### 8.2. Large Class và những lý do thay đổi không liên quan

Một `OrderManager` vừa hiểu XML cũ của cổng thanh toán, JSON của hãng vận chuyển và nội dung email có nhiều nguồn thay đổi độc lập. Tách adapter và policy cho từng ranh giới có thể giảm coupling của lõi nghiệp vụ. Song lớp điều phối chung vẫn có thể cần biết nhiều **hợp đồng trừu tượng**; đó là cộng tác hợp lệ.

### 8.3. Duplicate Code và coupling ngầm

Hai service có công thức tính phí giống nhau nhưng không phụ thuộc nhau qua import. Tuy vậy, chúng **phụ thuộc ngữ nghĩa**: khi chính sách đổi, cả hai phải cùng đổi mới giữ kết quả nhất quán. Nếu có bằng chứng cùng rule, một điểm sở hữu chính sách giúp giảm lan truyền. Nếu một bên tính theo chính sách lịch sử, việc hợp nhất có thể gây sai nghiệp vụ.

### 8.4. Feature Envy và rò rỉ cấu trúc dữ liệu

Một `DiscountService` phải lần lượt gọi `order.getCustomer().getLoyalty().getTier()` có thể đang coupling với cấu trúc sâu của `Order`. Phương án tốt không nhất thiết là “dời mọi logic vào Order”: có thể cần một value object hoặc contract cung cấp đúng thông tin của chính sách giảm giá. Hãy dựa vào trách nhiệm ra quyết định và hướng thay đổi.

### 8.5. Shotgun Surgery là triệu chứng phạm vi sửa lớn

Nếu một yêu cầu “đổi mã trạng thái giao hàng từ đối tác” khiến nhóm phải sửa checkout, fulfillment, support, reporting và notification, hãy tìm **chi tiết đối tác đang rò rỉ**. Nếu thêm một trạng thái nghiệp vụ mới có tác động thật tới tất cả luồng, nhiều thay đổi có thể là bắt buộc, dù thiết kế tốt.

## 9. Phương pháp chẩn đoán coupling từ một ticket cụ thể

Dùng tình huống “đối tác vận chuyển đổi JSON” để luyện một quy trình có thể lặp lại.

### Bước 1: Viết lại yêu cầu bằng ngôn ngữ hành vi

Ví dụ:

> Sau khi nâng cấp API đối tác, khách vẫn xem được phí, hệ thống vẫn tạo được vận đơn và nhân viên hỗ trợ vẫn đọc được trạng thái. Không thay đổi ý nghĩa các trạng thái nghiệp vụ hiện hành.

Nêu rõ những gì **được thay đổi** (cách giao tiếp) và những gì **phải được bảo vệ** (hành vi nghiệp vụ). Nếu đối tác đổi cả cách tính phí hoặc thêm trạng thái có ý nghĩa mới, cần làm rõ yêu cầu trước khi quyết định phạm vi.

### Bước 2: Vẽ bản đồ tiêu thụ chi tiết

Từ các điểm vào, lần theo caller, kiểu dữ liệu, mapper, nơi lưu dữ liệu và consumer sự kiện. Ghi tên trường hoặc trạng thái cụ thể đang bị dùng.

| Thành phần | Phụ thuộc hiện tại | Có lý do phải biết chi tiết Partner X? |
| --- | --- | --- |
| `CheckoutService` | `fee_vnd`, `days_to_deliver` | Không; cần phí và thời gian ước tính theo domain |
| `FulfillmentService` | `partner_tracking_no` | Không; cần mã theo dõi hợp lệ |
| `SupportService` | `partner_status` | Không; cần ý nghĩa trạng thái |
| `PartnerXShippingAdapter` | Toàn bộ schema đối tác | Có; chính nó sở hữu việc dịch hợp đồng tích hợp |
| Bộ lưu response thô để audit | Có thể lưu payload đầy đủ kèm version | Có thể; tùy yêu cầu kiểm toán và quản trị dữ liệu |

### Bước 3: Xác định sự thay đổi lan theo **cạnh nào**

Đánh dấu:

- Cạnh phụ thuộc do **schema bên ngoài**.
- Cạnh phụ thuộc do **contract nội bộ**.
- Cạnh phụ thuộc do **quy tắc nghiệp vụ chung**.
- Cạnh phụ thuộc do **dữ liệu / trạng thái / thứ tự**.

Điểm cần xử lý là cạnh buộc một thành phần biết chuyện **nằm ngoài trách nhiệm** của nó. Không xóa cạnh cần thiết chỉ vì muốn sơ đồ trông ít mũi tên hơn.

### Bước 4: Thu thập bằng chứng

Kiểm tra code path, đọc các test liên quan, tái hiện phản hồi giả lập từ đối tác và xem vài PR đổi API trước đây (nếu có). Một test hợp đồng nên xác nhận rằng phản hồi JSON chuẩn được chuyển thành `ShippingQuote` hoặc `ShipmentStatus` đúng; test luồng xác nhận checkout vẫn dùng ý nghĩa đó.

### Bước 5: Đề xuất thay đổi nhỏ nhất và kiểm tra tác động

Đối với ticket này, refactoring khả thi là đặt mapper ở adapter và thay chỗ đọc raw field bằng `ShippingGateway`. Trước khi áp dụng rộng, kiểm tra liệu các luồng có thực sự cùng nghĩa, cùng đơn vị tiền và cách xử lý trạng thái không.

Kết luận chẩn đoán nên có cấu trúc:

> “Ba service nghiệp vụ đang hiểu trực tiếp schema Partner X; yêu cầu đổi schema buộc sửa cả ba. Chuyển ánh xạ JSON sang adapter dùng chung giúp cập nhật schema tại một ranh giới. Cần test contract adapter và test luồng báo giá, tạo vận đơn, tra cứu trạng thái.”

Đây là kết luận có hành vi, bằng chứng và cách xác minh. “Coupling cao, cần áp dụng SOLID” không đủ để quyết định kỹ thuật.

## 10. Refactoring để giảm coupling: chọn theo loại phụ thuộc

Không phải mọi trường hợp đều cần thêm interface hay tách microservice. Chọn kỹ thuật theo cơ chế gây lan truyền thay đổi.

| Vấn đề đã xác minh | Kỹ thuật đáng cân nhắc | Giới hạn / điều cần giữ |
| --- | --- | --- |
| Service biết schema API bên ngoài | **Adapter / Anti-corruption layer** | Mapper phải bảo vệ đơn vị, trạng thái lỗi, version |
| Logic chung có cùng ngữ nghĩa bị nhân bản | **Extract Function**, **Extract Class**, policy/service domain | Không gộp các quy tắc có hiệu lực khác nhau |
| Một lớp mang nhiều trách nhiệm độc lập | **Extract Class**, tách module theo trách nhiệm | Tránh tách thành nhiều lớp chỉ chuyển tiếp vô nghĩa |
| Logic đọc sâu dữ liệu của bên khác | **Move Function**, tạo value object hoặc domain operation | Đặt quyết định nơi có thẩm quyền nghiệp vụ |
| Caller phụ thuộc vào triển khai khó thay thế | **Dependency Inversion**, injection theo interface cần thiết | Abstraction phải đại diện nhu cầu thật của caller |
| Nhiều bên sửa trạng thái chung | **Encapsulate Variable**, chỉ định owner, giao dịch hoặc message contract | Chú ý nhất quán, concurrency và tính bền vững dữ liệu |
| Nhiều bước phải thực hiện theo thứ tự ẩn | Đóng gói workflow, state machine, command/use case rõ ràng | Bảo vệ thứ tự, failure handling và retry |
| Consumer phụ thuộc schema triển khai của event | Event schema có phiên bản, chuyển đổi ở biên, hợp đồng tương thích | Event không tự xóa coupling; có thể tăng phụ thuộc thời gian và debug |

### Khi nào nên thêm interface?

Interface có ích khi nó mô tả **một hợp đồng thuộc về phía sử dụng** và che giấu chi tiết dễ thay đổi của nhà cung cấp. Ví dụ `ShippingGateway.quote(...)` dùng `ShippingQuote` là hợp đồng mà checkout thực sự cần.

Interface ít có ích nếu chỉ sao chép toàn bộ `PartnerXClient` thành `IPartnerXClient` với cùng tên hàm, cùng raw JSON và cùng mã lỗi. Khi đó coupling ngữ nghĩa vẫn còn.

### Khi nào sự phụ thuộc là hợp lý?

- Module điều phối use case thường phải gọi nhiều thành phần; đây có thể là fan-out cần thiết.
- Một kiểu giá trị ổn định như `Money` được sử dụng rộng rãi có fan-in cao nhưng hữu ích.
- Một thay đổi nghiệp vụ xuyên suốt **bắt buộc** cập nhật UI, nghiệp vụ, hợp đồng và lưu trữ. Không có abstraction nào khiến yêu cầu thực tế biến mất.
- Một thay đổi nhỏ, ít lặp lại có thể chưa đáng thêm tầng gián tiếp và chi phí hiểu mã.

Câu hỏi chọn refactoring là: **Sự phức tạp mới có thấp hơn chi phí thay đổi và rủi ro mà nó loại bỏ không?**

## 11. Test dùng để bảo vệ ranh giới phụ thuộc

Refactoring giảm coupling phải chứng minh rằng các caller giữ được hành vi và adapter ánh xạ đúng dữ liệu đối tác.

### 11.1. Test mapping tại ranh giới

Ví dụ kiểm tra một phản hồi hợp lệ:

~~~typescript
it("maps Partner X quote into domain shipping quote", async () => {
  const api = {
    getQuote: jest.fn().mockResolvedValue({
      fee_vnd: 25_000,
      days_to_deliver: 3,
    }),
  } as unknown as PartnerXApi;

  const gateway = new PartnerXShippingAdapter(api);

  await expect(gateway.quote({
    destinationPostalCode: "700000",
    weightGrams: 800,
  })).resolves.toEqual({
    feeVnd: 25_000,
    estimatedDays: 3,
  });

  expect(api.getQuote).toHaveBeenCalledWith({
    postal_code: "700000",
    grams: 800,
  });
});
~~~

Bài test này xác nhận phép ánh xạ **trong ví dụ**; cần test thêm cho status không biết, lỗi đối tác, thiếu trường, sai đơn vị tiền tệ và timeout theo contract thực. Mock ở đây không thay thế được kiểm thử tích hợp với API thật hoặc fixture theo phiên bản schema đã thỏa thuận.

### 11.2. Test phía sử dụng chỉ quan tâm ý nghĩa nghiệp vụ

Trong test `CheckoutService`, dùng một fake của `ShippingGateway` trả về `ShippingQuote`. Assert số tiền và thời gian hiển thị; test không cần biết JSON của Partner X. Điều này thể hiện ranh giới đã được tách: đổi format đối tác không bắt buộc test checkout phải sửa fixture raw JSON.

Trong test `SupportService`, fake gateway trả `DELIVERED`; assert hệ thống hiển thị đơn đã giao. Sau đó test adapter riêng với mã `D_DONE`. Nếu một ngày mã đối tác đổi, test adapter có thể cập nhật trong khi ý nghĩa `DELIVERED` ở tầng nghiệp vụ vẫn giữ nguyên.

### 11.3. Các điểm kiểm tra cần cân nhắc

- **Contract test:** adapter đọc/ghi đúng schema, đơn vị, mã lỗi và version.
- **Use-case test:** báo giá, tạo vận đơn, hỗ trợ khách giữ kết quả kỳ vọng.
- **Failure test:** timeout, retry, lỗi ngoài danh sách, thiếu dữ liệu không bị hiểu thành trạng thái thành công.
- **Tương thích triển khai:** nếu có nhiều service, consumer cũ và mới có thể đọc hợp đồng trong giai đoạn chuyển tiếp không?
- **Kiểm soát side effect:** không tạo vận đơn hoặc tính tiền trùng khi có retry ngoài dự kiến.

Coverage giúp tìm phần mã chưa được chạy trong test; nó **không chứng minh** hợp đồng tích hợp an toàn. Kết quả test phải được đọc cùng với nội dung assert và các tình huống lỗi có ý nghĩa.

## 12. Những sai lầm thường gặp

### 12.1. Xóa mọi lời gọi trực tiếp bằng interface

Thêm `IUserService`, `IOrderService` và `IPriceService` cho từng lớp mà không rõ nhu cầu thay thế có thể tăng số file và làm việc đọc mã khó hơn. Interface không có ý nghĩa chỉ tạo thêm một tầng phụ thuộc.

### 12.2. Coi ít dependency là thiết kế tốt

Một lớp có ít import nhưng đọc biến toàn cục hoặc JSON không được khai báo có thể coupling ngữ nghĩa rất cao. Một lớp điều phối có nhiều dependency được tiêm vào, mỗi dependency có hợp đồng rõ, có thể dễ bảo trì hơn.

### 12.3. Gộp tất cả dữ liệu vào một “Context” lớn

Truyền `SystemContext` chứa database, cache, API client, người dùng và cấu hình cho mọi hàm giúp giảm số tham số bề ngoài nhưng làm tăng dữ liệu/khả năng mà từng hàm có quyền biết. Ưu tiên contract phù hợp với trách nhiệm, tránh đối tượng “túi đồ” không có ranh giới.

### 12.4. Thay lời gọi đồng bộ bằng event và cho rằng hết coupling

Producer và consumer vẫn phụ thuộc vào ý nghĩa và schema sự kiện. Sự bất đồng bộ bổ sung thứ tự không bảo đảm, phát lại, tính nhất quán cuối cùng và lỗi khó lần theo. Chỉ dùng khi lợi ích tách thời gian, mở rộng hoặc tổ chức phù hợp.

### 12.5. Đếm số file thay đổi rồi kết luận Shotgun Surgery

Một yêu cầu thêm trường thông tin cho người dùng có thể hợp lý khi phải đổi DTO, form, API, persistence và test. Hãy tìm các **điểm ra quyết định trùng nhau** hoặc **chi tiết không thuộc trách nhiệm** bị sao chép. Số file là tín hiệu để tìm hiểu thêm, không phải tiêu chí kết tội.

### 12.6. Cải tổ toàn bộ kiến trúc vì một thay đổi nhỏ

Đưa mọi chức năng vào plugin engine hay tách thành microservice chỉ để xử lý một API đổi tên trường thường gây chi phí vận hành lớn hơn lợi ích. Một adapter nhỏ, có test, có thể đã đủ.

## 13. Bài tập tự thực hành

### Tình huống A: Ít import nhưng sửa nhiều nơi

Ba service không import lẫn nhau, nhưng cùng sử dụng literal `"D_DONE"` để nhận biết đơn đã giao. Khi đối tác đổi mã, cả ba cùng phải sửa. Coupling nằm ở đâu?

**Gợi ý đáp án:** Có **phụ thuộc ngữ nghĩa vào cùng một contract bên ngoài**, dù không có cạnh import giữa service. Nên xác định ranh giới sở hữu trạng thái và cân nhắc chuyển mã đối tác sang enum trạng thái domain tại adapter.

### Tình huống B: Một service có fan-out lớn

`CheckoutOrchestrator` gọi kho, giá, thanh toán, vận chuyển và lưu đơn. Fan-out của nó cao. Có thể kết luận đây là Large Class và phải tách ngay không?

**Gợi ý đáp án:** Chưa. Điều phối các bước của một use case có thể là một trách nhiệm hợp lý. Cần đọc liệu nó có chứa logic chi tiết của từng subsystem, nhiều lý do thay đổi độc lập hoặc xử lý lỗi khó kiểm thử không.

### Tình huống C: Số đo instability

Package `A` có `Ca = 8`, `Ce = 2`; package `B` có `Ca = 1`, `Ce = 5`. Hãy tính I và giải thích điều gì **không thể** kết luận từ con số.

**Đáp án:** `I(A) = 2/(8+2) = 0,20`; `I(B) = 5/(1+5) ≈ 0,83`. A được nhiều package khác phụ thuộc hơn so với số phụ thuộc nó có ra ngoài; B thì ngược lại. Không thể kết luận A ít lỗi, B nhiều lỗi hoặc bắt buộc phải refactor B. Cần biết vai trò và độ ổn định của contract.

### Tình huống D: Hai yêu cầu, hai phạm vi khác nhau

Yêu cầu 1: “Đối tác vận chuyển đổi tên trường JSON nhưng ý nghĩa không đổi.” Yêu cầu 2: “Khách được chọn giao hàng trong khung giờ cụ thể và phải xác nhận khung giờ ở trang đặt đơn.” Vì sao phạm vi thay đổi hợp lý khác nhau?

**Gợi ý đáp án:** Yêu cầu 1 chủ yếu là thay đổi tại ranh giới tích hợp nếu có adapter phù hợp. Yêu cầu 2 thêm một khái niệm nghiệp vụ, có thể hợp lý khi đổi UI, request/response, validation, lưu trữ, contract giao vận và test. Việc nhiều thành phần đổi ở yêu cầu 2 không tự chứng minh coupling xấu.

### Tình huống E: Thiết kế interface

Nhóm đề xuất `interface IPartnerXClient` có phương thức `getQuote(): Promise<PartnerXRawQuote>` rồi cho mọi service phụ thuộc vào đó. Thiết kế có giảm phạm vi thay đổi schema của đối tác không?

**Gợi ý đáp án:** Chỉ giảm phụ thuộc vào **lớp triển khai**, chưa che giấu raw schema. Nếu `PartnerXRawQuote` đổi, caller vẫn chịu tác động. Một contract phía ứng dụng như `ShippingGateway.quote(): Promise<ShippingQuote>` có khả năng cô lập thay đổi tốt hơn, nếu phản ánh đúng nhu cầu nghiệp vụ.

## 14. Checklist khi đánh giá coupling trước refactoring

- [ ] Tôi xác định rõ **cấp độ thành phần** đang phân tích: hàm, lớp, module, package hay service.
- [ ] Tôi mô tả một **yêu cầu thay đổi cụ thể** và hành vi nào phải giữ nguyên.
- [ ] Tôi đã tìm cả phụ thuộc tĩnh, schema, ngữ nghĩa, trạng thái chung, thứ tự và contract runtime có liên quan.
- [ ] Tôi phân biệt các vị trí **phải sửa**, **phải kiểm tra** và **phải phối hợp**.
- [ ] Tôi có bằng chứng rằng một thành phần đang hiểu chi tiết **không thuộc trách nhiệm** của nó.
- [ ] Tôi không dùng fan-in, fan-out, Ca, Ce, instability hoặc số file sửa như bằng chứng duy nhất.
- [ ] Tôi xem xét coupling cần thiết giữa các use case và khả năng rò rỉ chi tiết triển khai.
- [ ] Tôi chọn ranh giới sở hữu quy tắc rõ ràng; abstraction mới có ý nghĩa từ phía sử dụng.
- [ ] Tôi xác nhận các luồng lỗi, retry, dữ liệu lịch sử và khả năng tương thích nếu chúng liên quan.
- [ ] Tôi có test bảo vệ contract ở biên và hành vi của những luồng bị ảnh hưởng.

**Điểm cốt lõi:** Coupling đáng quan tâm vì nó quyết định **một thay đổi hợp lệ phải lan xa đến đâu, ai phải phối hợp và có bao nhiêu hành vi có nguy cơ bị ảnh hưởng**. Chẩn đoán tốt không dừng ở việc đếm dependency; nó chỉ ra *cạnh phụ thuộc nào gây chi phí thay đổi, vì sao cạnh đó tồn tại, bằng chứng gì xác nhận rủi ro và refactoring nhỏ nhất nào có thể kiểm chứng*.
