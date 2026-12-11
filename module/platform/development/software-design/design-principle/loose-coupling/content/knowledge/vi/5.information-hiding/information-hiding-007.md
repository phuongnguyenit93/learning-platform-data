# Liên hệ nguyên tắc biết ít nhất với Law of Demeter

Bài học này thuộc module `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`, trong chương **Che giấu thông tin**. Module hướng dẫn thiết kế các thành phần liên kết lỏng để giảm tác động dây chuyền khi thay đổi triển khai, đồng thời duy trì hợp đồng cộng tác rõ ràng. Người học nhận diện phụ thuộc chặt và sử dụng encapsulation, Dependency Inversion, dependency injection cùng kiểm thử ranh giới để cải thiện khả năng bảo trì. Bài học này giải thích cách nguyên tắc biết ít nhất được thể hiện qua Law of Demeter và cách áp dụng nó để hạn chế việc một đối tượng phải hiểu cấu trúc nội bộ của nhiều đối tượng khác.

## 1. Từ nguyên tắc biết ít nhất đến Law of Demeter

Nguyên tắc biết ít nhất (Principle of Least Knowledge) khuyến khích một thành phần chỉ biết những gì cần thiết để thực hiện trách nhiệm của mình. Khi cộng tác với một đối tượng khác, nó nên sử dụng hợp đồng mà đối tượng đó công bố, thay vì lần theo các đối tượng nội bộ mà đối tượng kia đang quản lý.

**Law of Demeter (LoD)** là một hướng dẫn thiết kế cụ thể hóa ý tưởng này ở mức lời gọi phương thức. Một phương thức nên gửi thông điệp đến những đối tượng mà nó có quan hệ cộng tác trực tiếp, thường được gọi là “bạn bè” (friends), và tránh điều khiển một chuỗi đối tượng xa lạ thông qua các đối tượng trung gian.

Ví dụ, đoạn mã sau buộc bên gọi biết rằng một đơn hàng chứa khách hàng, khách hàng có tài khoản thành viên, tài khoản có hạng thành viên và hạng thành viên lưu tỷ lệ giảm giá:

```ts
const rate = order
  .getCustomer()
  .getMembership()
  .getTier()
  .getDiscountRate();
```

Nếu cấu trúc thành viên thay đổi, bên gọi có thể phải sửa dù mục tiêu nghiệp vụ vẫn chỉ là “lấy mức giảm giá áp dụng cho đơn hàng”. LoD khuyến khích đưa hành vi về nơi sở hữu thông tin hoặc cung cấp một hợp đồng thể hiện đúng ý định nghiệp vụ.

```ts
const rate = order.discountRate();
```

Trong ví dụ thứ hai, bên gọi chỉ biết `Order` cung cấp khả năng `discountRate()`. `Order` chịu trách nhiệm tìm hoặc tính mức giảm giá theo mô hình nội bộ của nó. Nếu sau này dữ liệu thành viên được lưu ở một cấu trúc khác, các bên gọi không cần biết thay đổi đó.

LoD không phải quy tắc về số dấu chấm trong một dòng. Nó là cách suy nghĩ về quan hệ cộng tác, quyền sở hữu thông tin và mức hiểu biết mà một thành phần cần có.

## 2. “Bạn bè” của một phương thức là những ai?

Một cách diễn đạt phổ biến của Law of Demeter cho một phương thức `M` trong đối tượng `A` là `M` nên gọi phương thức trên:

1. Chính đối tượng hiện tại (`this`).
2. Các đối tượng được truyền trực tiếp vào `M` như tham số.
3. Các đối tượng được `M` tạo ra.
4. Các đối tượng là thành phần trực tiếp của `A` (field hoặc thuộc tính mà `A` sở hữu).

Đây là cách ghi nhớ thực dụng, không phải một bộ quy tắc cú pháp tuyệt đối cho mọi ngôn ngữ. Điều cốt lõi là một phương thức không nên đi xuyên qua một đối tượng trung gian để điều khiển một đối tượng mà nó không có quan hệ cộng tác trực tiếp.

```mermaid
flowchart TD
    A[Order method] --> B[Order itself]
    A --> C[Direct parameter]
    A --> D[Object created by method]
    A --> E[Direct field / collaborator]
    C -. avoid navigating through .-> F[Parameter's internal object]
    E -. avoid exposing .-> G[Collaborator's internal object]
```

Ví dụ, nếu `Order` nhận một `DiscountPolicy` qua tham số, gọi `policy.discountFor(...)` là tương tác với một đối tượng được truyền trực tiếp. Nhưng nếu phương thức lấy `order.getCustomer().getMembership().getTier()` rồi tự điều khiển từng đối tượng, nó đang dựa vào cấu trúc nội bộ của chuỗi đó.

## 3. Method chaining và train wreck

Một chuỗi gọi dài qua nhiều đối tượng thường được gọi là *train wreck*. Nó có thể biểu hiện rằng bên gọi đang điều hướng một object graph thay vì yêu cầu một hành vi từ đối tượng sở hữu thông tin.

Ví dụ trong hệ thống đặt vé:

```ts
const seatLabel = booking
  .getTrip()
  .getVehicle()
  .getLayout()
  .getSeat(booking.seatId)
  .getDisplayLabel();
```

Đoạn mã này khiến `Booking` hoặc thành phần đang xử lý booking biết nhiều chi tiết: chuyến đi có phương tiện, phương tiện có sơ đồ ghế, sơ đồ có ghế và ghế có nhãn hiển thị. Nếu hệ thống đổi cách chọn ghế hoặc cách tổ chức layout, bên gọi phải thay đổi.

Có thể chuyển trách nhiệm đến đối tượng có đủ thông tin:

```ts
class Booking {
  constructor(
    private readonly trip: Trip,
    private readonly seatId: string,
  ) {}

  seatLabel(): string {
    return this.trip.seatLabel(this.seatId);
  }
}

class Trip {
  constructor(private readonly vehicle: Vehicle) {}

  seatLabel(seatId: string): string {
    return this.vehicle.seatLabel(seatId);
  }
}
```

Bên sử dụng chỉ gọi `booking.seatLabel()`. `Booking` trao đổi với `Trip`, còn `Trip` biết cách hỏi `Vehicle`. Mỗi đối tượng chịu trách nhiệm với cộng tác viên trực tiếp của mình.

Tuy nhiên, không phải mọi chuỗi gọi đều là train wreck. Một API fluent hoặc builder được thiết kế để trả về chính đối tượng đang xây dựng có thể tạo chuỗi gọi rõ nghĩa. Việc truy cập một value object bất biến như `money.amount` cũng có thể hợp lý nếu nó là giá trị được công bố trong hợp đồng. Cần đánh giá mức phụ thuộc vào cấu trúc và hành vi, không chỉ đếm số dấu chấm.

## 4. Vì sao vi phạm LoD làm tăng liên kết?

Khi một phương thức truy cập sâu vào object graph, nó phải biết nhiều chi tiết về cấu trúc đối tượng khác. Điều đó tạo ra một số dạng ràng buộc:

- **Ràng buộc cấu trúc:** bên gọi phụ thuộc vào đường dẫn thuộc tính và quan hệ lồng nhau.
- **Ràng buộc kiểu dữ liệu:** bên gọi phải biết kiểu của nhiều đối tượng trung gian và giá trị trả về.
- **Ràng buộc hành vi:** bên gọi có thể phải biết thứ tự gọi, trạng thái hợp lệ hoặc quy tắc phối hợp giữa các đối tượng.
- **Ràng buộc vòng đời:** bên gọi có thể phải biết đối tượng nào được khởi tạo trước, đối tượng nào có thể vắng mặt hoặc ai chịu trách nhiệm lưu thay đổi.
- **Ràng buộc thay đổi:** thay đổi nội bộ ở một đối tượng xa có thể lan đến nhiều nơi đã lần theo cấu trúc của nó.

Ví dụ, nếu nhiều module tự truy cập `customer.membership.tier.discountRate`, việc đổi chương trình thành viên sang một dịch vụ bên ngoài có thể ảnh hưởng đồng thời đến checkout, báo giá, hoàn tiền và báo cáo. Nếu các module chỉ yêu cầu `pricing.quote(order)` hoặc `order.discountRate()`, phần tích hợp thành viên có thể được thay đổi trong phạm vi nhỏ hơn.

LoD vì vậy hỗ trợ encapsulation: mỗi đối tượng giữ quyền kiểm soát dữ liệu và quy tắc của nó. Nó cũng hỗ trợ Dependency Inversion khi bên sử dụng cộng tác qua abstraction có ý nghĩa thay vì phụ thuộc vào các lớp triển khai cụ thể.

## 5. Ví dụ: lấy thông tin thành viên để tính giá

Giả sử mô hình ban đầu để lộ toàn bộ cấu trúc thành viên:

```ts
class CheckoutService {
  calculateTotal(order: Order): Money {
    const tier = order.customer.membership.tier;
    const rate = tier.discountRate;
    const discount = order.subtotal.multiply(rate);
    return order.subtotal.subtract(discount);
  }
}
```

`CheckoutService` biết `Order` có `customer`, `customer` có `membership`, `membership` có `tier`, và `tier` có `discountRate`. Nếu chính sách thành viên thay đổi cách tính, hoặc dữ liệu hạng thành viên chuyển sang một nguồn khác, `CheckoutService` bị ảnh hưởng.

Một cách cải thiện là để `Order` cung cấp hành vi theo ngôn ngữ nghiệp vụ:

```ts
class Order {
  constructor(
    private readonly subtotal: Money,
    private readonly customer: Customer,
  ) {}

  totalAfterMembershipDiscount(): Money {
    const discount = this.customer.discountFor(this.subtotal);
    return this.subtotal.subtract(discount);
  }
}

class Customer {
  constructor(private readonly membership: Membership) {}

  discountFor(amount: Money): Money {
    return this.membership.discountFor(amount);
  }
}

class Membership {
  constructor(private readonly policy: MembershipPolicy) {}

  discountFor(amount: Money): Money {
    return this.policy.discountFor(amount);
  }
}

interface MembershipPolicy {
  discountFor(amount: Money): Money;
}
```

Giờ đây, `CheckoutService` có thể gọi `order.totalAfterMembershipDiscount()`. Mỗi đối tượng chỉ cộng tác với đối tượng trực tiếp mà nó sở hữu hoặc nhận vào. `Membership` có thể thay đổi cách lưu hạng hoặc implementation của chính sách mà không để lộ cấu trúc đó ra ngoài.

Trong một thiết kế thực tế, cần quyết định `Order` hay một domain service sở hữu quy tắc tính tổng. Ví dụ trên minh họa cách chuyển trách nhiệm; không có nghĩa mọi thao tác phải được đặt vào entity. Hãy đặt hành vi ở nơi có đủ dữ liệu và có trách nhiệm nghiệp vụ phù hợp.

## 6. Kết hợp Law of Demeter với encapsulation

Encapsulation bảo vệ trạng thái và quyết định nội bộ bằng cách công bố một bề mặt sử dụng có kiểm soát. LoD bổ sung một câu hỏi cụ thể: khi sử dụng bề mặt đó, bên gọi có phải tiếp tục đi sâu vào những đối tượng mà nó không sở hữu không?

Một đối tượng có thể có nhiều getter công khai nhưng vẫn đóng gói kém nếu các getter liên tục trả về đối tượng nội bộ để bên gọi tự điều khiển. Ví dụ:

```ts
const account = customer.getAccount();
const status = account.getSubscription().getStatus();
```

Nếu bên gọi chỉ cần biết khách hàng có đang sử dụng dịch vụ hay không, một hợp đồng như `customer.hasActiveSubscription()` có thể che giấu tốt hơn cấu trúc tài khoản và gói đăng ký.

```ts
class Customer {
  constructor(private readonly account: Account) {}

  hasActiveSubscription(): boolean {
    return this.account.hasActiveSubscription();
  }
}
```

Phương thức mới diễn đạt đúng nhu cầu của bên gọi. Khi `Account` thay đổi cách biểu diễn subscription, `Customer` có thể thích nghi bên trong. Các bên gọi không cần sửa theo cấu trúc đó.

Đừng biến mọi getter thành một phương thức nghiệp vụ mới chỉ để tuân thủ một quy tắc hình thức. Hãy giữ API nhỏ, thể hiện ý định và tránh công khai các đối tượng nội bộ khi bên gọi không cần quản lý chúng.

## 7. Kết hợp với Dependency Inversion và Dependency Injection

Law of Demeter tập trung vào đối tượng mà một phương thức được phép cộng tác trực tiếp. Dependency Inversion Principle tập trung vào hướng phụ thuộc: chính sách cấp cao nên phụ thuộc vào abstraction phù hợp, còn chi tiết triển khai thực hiện abstraction đó. Dependency Injection là cách cung cấp implementation từ bên ngoài.

Ba ý tưởng bổ trợ nhau:

1. LoD khuyến khích một đối tượng yêu cầu hành vi từ cộng tác viên trực tiếp.
2. Encapsulation giữ cấu trúc và quy tắc nội bộ sau API có ý nghĩa.
3. DIP/DI giúp cộng tác viên được mô tả bằng abstraction và được cung cấp từ composition root.

Ví dụ, một dịch vụ thông báo chỉ cần một cổng gửi biên nhận:

```ts
interface ReceiptSender {
  send(receipt: Receipt): Promise<void>;
}

class OrderApplicationService {
  constructor(private readonly receiptSender: ReceiptSender) {}

  async complete(order: Order): Promise<void> {
    const receipt = order.createReceipt();
    await this.receiptSender.send(receipt);
  }
}
```

`OrderApplicationService` cộng tác trực tiếp với `Order` và `ReceiptSender`. Nó không lần theo `order.customer.profile.emailSettings.smtpClient`. Bộ điều hợp cụ thể của `ReceiptSender` quản lý nhà cung cấp email, còn ứng dụng cung cấp implementation qua constructor injection.

Việc tạo một interface không tự động bảo đảm LoD. Nếu interface trả về một object graph lớn hoặc buộc bên gọi điều khiển các chi tiết nội bộ, mức hiểu biết vẫn cao. Abstraction cần diễn đạt đúng khả năng mà bên sử dụng cần.

## 8. Khi nào method chaining là hợp lý?

LoD thường bị hiểu nhầm thành “không được gọi nhiều phương thức liên tiếp” hoặc “một dòng chỉ được có một dấu chấm”. Cách hiểu này quá máy móc. Điều cần tránh là điều hướng qua các đối tượng trung gian để sử dụng chi tiết nội bộ của đối tượng xa.

Những trường hợp method chaining có thể hợp lý:

- **Fluent interface hoặc builder:** mỗi phương thức trả về cùng builder để cấu hình một đối tượng trước khi build.
- **Pipeline trên abstraction ổn định:** chuỗi thao tác là API công khai được thiết kế để ghép nối, chẳng hạn stream hoặc query builder.
- **Value object bất biến:** truy cập trường hoặc phương thức của một giá trị như `Money`, `DateRange` hoặc `Coordinates` khi giá trị đó là một phần hợp đồng được công bố.
- **Cấu trúc dữ liệu cục bộ:** thao tác trên collection hoặc object do chính phương thức tạo ra và kiểm soát.

Ví dụ builder:

```ts
const request = HttpRequestBuilder
  .create()
  .withMethod("POST")
  .withHeader("content-type", "application/json")
  .withBody(payload)
  .build();
```

Chuỗi này là một API có chủ đích; các lời gọi tiếp theo thao tác trên cùng builder. Nó không yêu cầu bên gọi biết các đối tượng nội bộ của một đối tượng nghiệp vụ khác.

Trường hợp cần cân nhắc:

```ts
const city = order.getCustomer().getAddress().getCity();
```

Nếu bên gọi chỉ cần địa điểm giao hàng, có thể dùng `order.deliveryAddress()` hoặc `order.deliveryCity()` tùy hợp đồng. Nếu `Address` là value object bất biến được công bố có chủ đích, `order.deliveryAddress().city` cũng có thể là một thiết kế chấp nhận được. Quyết định phụ thuộc vào quyền sở hữu, tính ổn định của kiểu trả về và mức hiểu biết mà bên gọi phải duy trì.

## 9. Tránh tạo “Tell, Don't Ask” cực đoan

LoD thường được nhắc cùng nguyên tắc *Tell, Don't Ask*: thay vì lấy dữ liệu nội bộ rồi tự quyết định cách đối tượng nên hành động, hãy yêu cầu đối tượng thực hiện hành vi mà nó sở hữu. Tuy nhiên, không phải mọi truy vấn dữ liệu đều sai.

Có những trường hợp bên gọi thực sự cần dữ liệu để hiển thị, báo cáo hoặc đưa ra quyết định ở lớp điều phối. Ví dụ, một controller có thể nhận một DTO chứa `displayName`, `status` và `total` để render giao diện. Nếu DTO là dữ liệu đọc được thiết kế cho mục đích đó, việc truy cập trường không nhất thiết vi phạm tinh thần LoD.

Điều đáng lo là khi một thành phần vừa truy vấn sâu vào mô hình nghiệp vụ vừa tự thực hiện các quy tắc thuộc về những đối tượng bên trong. Cách làm này phân tán logic, làm lộ cấu trúc và khiến nhiều nơi phải hiểu cùng một bất biến.

Hãy phân biệt:

- **Đọc dữ liệu để trình bày:** thường phù hợp với DTO hoặc read model được thiết kế rõ ràng.
- **Đọc trạng thái nội bộ để quyết định nghiệp vụ:** nên xem xét chuyển quyết định về đối tượng hoặc module sở hữu quy tắc.
- **Điều khiển nhiều đối tượng lồng nhau:** thường là dấu hiệu cần xem lại ranh giới trách nhiệm.
- **Điều phối các cộng tác viên cấp cao:** có thể là trách nhiệm hợp lệ của application service, miễn là nó không cần biết chi tiết nội bộ của từng cộng tác viên.

## 10. Kiểm thử thiết kế tuân thủ tinh thần LoD

Kiểm thử có thể cho thấy mức độ một thành phần phụ thuộc vào cấu trúc nội bộ của thành phần khác.

### 10.1. Kiểm thử hành vi qua hợp đồng

Khi kiểm thử `OrderApplicationService`, thay `ReceiptSender` bằng fake và xác nhận dịch vụ gửi đúng biên nhận. Không cần dựng toàn bộ cấu trúc tài khoản, hồ sơ, cấu hình email và SMTP client nếu use case chỉ cần một hợp đồng gửi biên nhận.

```ts
const sent: Receipt[] = [];

const fakeSender: ReceiptSender = {
  async send(receipt) {
    sent.push(receipt);
  },
};

const service = new OrderApplicationService(fakeSender);
await service.complete(order);

assert.equal(sent.length, 1);
assert.equal(sent[0].orderId, order.id);
```

Kiểm thử tập trung vào kết quả quan sát được. Nếu một thay đổi nội bộ trong `Order` buộc test của application service phải dựng lại nhiều tầng object giả, đó có thể là tín hiệu hợp đồng đang để lộ cấu trúc.

### 10.2. Kiểm thử module và ranh giới kiến trúc

Có thể dùng quy tắc kiến trúc hoặc static analysis để phát hiện import không mong muốn, truy cập package nội bộ hoặc phụ thuộc ngược. Một số công cụ cũng có thể tìm các chuỗi truy cập thuộc tính dài trong những vùng mã quan trọng.

Không nên dùng độ dài chuỗi gọi như một lỗi tự động cho mọi trường hợp. Một builder hợp lệ có thể có nhiều bước; một chuỗi ngắn vẫn có thể làm lộ chi tiết nhạy cảm. Kết quả phân tích tĩnh nên được xem xét theo ngữ nghĩa và quyền sở hữu đối tượng.

### 10.3. Kiểm thử hợp đồng của cộng tác viên

Kiểm thử implementation của `ReceiptSender` hoặc `MembershipPolicy` riêng để xác nhận adapter tuân thủ hợp đồng. Khi thay nhà cung cấp, các bài kiểm thử nghiệp vụ của bên gọi có thể giữ nguyên nếu hợp đồng không đổi.

## 11. Những dấu hiệu nên xem lại mã nguồn

Khi review một thay đổi, hãy chú ý các dấu hiệu sau:

- Một phương thức gọi `getX().getY().getZ()` để truy cập trạng thái của đối tượng xa.
- Nhiều module lặp lại cùng một đường dẫn truy cập vào object graph.
- Bên gọi cần biết cách một đối tượng lưu trữ dữ liệu hoặc quản lý cộng tác viên của nó.
- Thay đổi một field nội bộ buộc nhiều caller sửa theo.
- Unit test của caller phải dựng nhiều tầng object chỉ để kiểm tra một hành vi đơn giản.
- Application service tự thực hiện quy tắc nghiệp vụ vốn thuộc về một domain object hoặc module khác.
- Interface công khai trả về implementation hoặc cấu trúc nội bộ của thư viện bên thứ ba.

Các dấu hiệu này không phải bằng chứng kết luận tự động. Hãy hỏi liệu bên gọi có thật sự cần biết chi tiết đó để thực hiện trách nhiệm hay không và ai nên sở hữu hành vi tương ứng.

## 12. Quy trình áp dụng Law of Demeter khi refactor

Khi gặp một chuỗi truy cập sâu hoặc một caller biết quá nhiều, có thể tiến hành theo các bước:

1. **Xác định ý định nghiệp vụ:** caller thực sự muốn biết điều gì hoặc yêu cầu hành động nào? Đặt tên bằng ngôn ngữ của use case.
2. **Tìm chủ sở hữu thông tin và quy tắc:** xác định đối tượng hoặc module nào có đủ dữ liệu và trách nhiệm để trả lời.
3. **Thiết kế API theo ý định:** tạo một phương thức hoặc hợp đồng nhỏ như `discountRate()`, `hasActiveSubscription()` hoặc `seatLabel()`.
4. **Di chuyển điều hướng vào bên trong:** để đối tượng sở hữu phối hợp với cộng tác viên trực tiếp của nó.
5. **Ẩn chi tiết không cần thiết:** giảm getter hoặc kiểu trả về phơi bày cấu trúc nội bộ; dùng DTO/value object khi dữ liệu cần được công bố có chủ đích.
6. **Giữ phụ thuộc có thể thay thế:** nếu cộng tác viên là hạ tầng hoặc dịch vụ ngoài, định nghĩa abstraction và cung cấp bằng dependency injection.
7. **Kiểm thử hành vi và hợp đồng:** xác nhận kết quả nghiệp vụ, lỗi và tác dụng phụ; kiểm thử adapter ở ranh giới của nó.
8. **Đánh giá chi phí gián tiếp:** bảo đảm API mới thể hiện trách nhiệm thực, tránh tạo nhiều phương thức chuyển tiếp vô nghĩa.

Refactor nên được thực hiện từng bước nhỏ để giữ hành vi quan sát được. Trước khi xóa API cũ đang được sử dụng, hãy chuyển caller và xác minh các consumer đã dùng hợp đồng mới.

## 13. Những cách áp dụng dễ gây phản tác dụng

**Đếm dấu chấm thay vì xem quan hệ:** cấm mọi chuỗi gọi có thể làm API khó dùng và không giải quyết phụ thuộc thực sự. Hãy kiểm tra caller có đi xuyên qua đối tượng trung gian để điều khiển một đối tượng xa hay không.

**Tạo phương thức chuyển tiếp cho mọi thuộc tính:** nếu mỗi getter bị thay bằng một phương thức chỉ trả nguyên một getter của đối tượng khác, cấu trúc vẫn bị phơi bày qua nhiều lớp. Phương thức mới nên diễn đạt một khả năng hoặc ý định có ý nghĩa.

**Đẩy mọi hành vi vào domain entity:** một entity không cần quản lý HTTP client, gửi email hoặc đọc file cấu hình. Hành vi nên ở đúng nơi sở hữu quy tắc; application service có thể điều phối các cổng hạ tầng qua hợp đồng.

**Ẩn dữ liệu cần thiết khỏi read model:** controller hoặc báo cáo có thể cần dữ liệu để trình bày. DTO được thiết kế rõ ràng có thể cung cấp dữ liệu cần thiết mà không buộc caller truy cập domain object graph.

**Tạo abstraction quá rộng:** một interface trả về nhiều đối tượng nội bộ hoặc yêu cầu caller gọi nhiều bước chi tiết vẫn giữ mức hiểu biết cao. Hãy thiết kế hợp đồng theo nhu cầu cụ thể của bên sử dụng.

**Coi LoD là quy tắc tuyệt đối:** có các API fluent, builder, collection và value object mà method chaining là tự nhiên. Áp dụng LoD cần dựa trên ý nghĩa, quyền sở hữu và độ ổn định của hợp đồng.

## 14. Checklist tự đánh giá

Khi xem xét một phương thức hoặc module, hãy tự hỏi:

- Phương thức đang gọi đối tượng nào: chính nó, tham số trực tiếp, đối tượng tự tạo hay cộng tác viên trực tiếp?
- Có đang lần theo một chuỗi đối tượng để lấy thông tin hoặc điều khiển một đối tượng xa không?
- Bên gọi có cần biết cấu trúc nội bộ của đối tượng trung gian không?
- Có thể thay chuỗi truy cập bằng một hành vi có tên theo ý định nghiệp vụ không?
- Đối tượng nào sở hữu dữ liệu và bất biến liên quan?
- Kiểu trả về có phải value object hoặc DTO được công bố có chủ đích không?
- API có che giấu được chi tiết triển khai mà caller không cần biết không?
- Kiểm thử của caller có thể dùng fake ở ranh giới mà không dựng toàn bộ object graph không?
- Có đang thêm lớp hoặc phương thức chuyển tiếp không mang lại trách nhiệm rõ ràng không?

## 15. Kết luận

Nguyên tắc biết ít nhất định hướng mỗi thành phần chỉ giữ lượng hiểu biết cần thiết để thực hiện trách nhiệm. Law of Demeter biến định hướng đó thành cách tổ chức lời gọi: cộng tác với chính mình, tham số trực tiếp, đối tượng được tạo và cộng tác viên trực tiếp; tránh điều hướng sâu qua các đối tượng trung gian để thao tác với cấu trúc nội bộ của đối tượng xa.

Khi kết hợp LoD với encapsulation, hợp đồng có ý nghĩa, Dependency Inversion và dependency injection, hệ thống giảm phụ thuộc vào cấu trúc object graph. Thay đổi cách lưu trữ hoặc tổ chức đối tượng bên trong có thể được xử lý tại ranh giới sở hữu nó, trong khi caller tiếp tục sử dụng hành vi ổn định. Hãy áp dụng quy tắc theo ngữ nghĩa và mục đích cộng tác, không biến nó thành việc đếm dấu chấm trong mã nguồn.
