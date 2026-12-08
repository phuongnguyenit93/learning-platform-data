# Kiểm chứng vòng đời, bất biến và quyền sở hữu trạng thái sau thay đổi

Một lớp lớn có thể vừa lưu thông tin đơn hàng, vừa quản lý thanh toán, vận chuyển, trạng thái xác nhận và gửi thông báo. Khi nhận diện **Large Class**, nhóm thường nghĩ đến **Extract Class**: đưa dữ liệu và phương thức liên quan sang lớp mới. Nhưng việc di chuyển thành viên có thể vô tình mở ra đường cập nhật trạng thái trái phép. Chẳng hạn, trước đây chỉ phương thức của lớp đơn hàng mới đánh dấu một đơn là đã giao; sau khi tách, mã bên ngoài có thể gọi trực tiếp phương thức cập nhật trạng thái vận chuyển dù đơn chưa được thanh toán.

Vì vậy, câu hỏi không dừng ở “lớp đã nhỏ hơn chưa?”. Cần kiểm chứng **vòng đời (lifecycle)** của đối tượng, **bất biến (invariant)** phải luôn đúng và **quyền sở hữu trạng thái (state ownership)** sau khi thay đổi cấu trúc. Đây là trọng tâm của bài thuộc chương **Lớp quá lớn** trong học phần Code Smell. Cách tiếp cận là đặt giả thuyết từ dấu hiệu như Large Class, Long Method, Duplicate Code, Feature Envy hoặc Shotgun Surgery; đối chiếu với ngữ cảnh, test và dữ liệu thay đổi rồi mới refactoring, thay vì chia lớp theo số dòng một cách máy móc.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **vòng đời**, **bất biến**, **quyền sở hữu trạng thái** và **nơi lưu trữ vật lý** của dữ liệu.
2. Nhận diện nguy cơ khi tách Large Class làm lộ trạng thái mutable, tạo nhiều nguồn sự thật hoặc cắt ngang quy tắc cần duy trì nguyên tử.
3. Thiết kế một ranh giới điều khiển chuyển trạng thái có ý nghĩa, ví dụ **Order** phối hợp với **PaymentState** mà không cho mã bên ngoài thay đổi trạng thái tùy ý.
4. Viết test kiểm chứng chuyển trạng thái hợp lệ, trường hợp bị từ chối, bất biến giữa nhiều đối tượng và dữ liệu khôi phục sau lưu trữ.
5. Xem xét tính nhất quán, transaction, cập nhật đồng thời, sự kiện bất đồng bộ và chiến lược tương thích sau refactoring.
6. Đánh giá hiệu quả bằng độ gắn kết trách nhiệm, phạm vi tác động khi sửa, khả năng đọc hiểu và bằng chứng vận hành, không chỉ bằng số dòng của lớp.

## 2. Ba khái niệm bắt buộc phải giữ rõ

### 2.1. Vòng đời: đối tượng được phép đi qua những trạng thái nào?

**Vòng đời** là tập trạng thái của một đối tượng hoặc quy trình và các **chuyển tiếp hợp lệ** giữa chúng. Ví dụ đơn hàng trong mô hình đơn giản có ba giai đoạn:

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Confirmed: confirm()
    Confirmed --> Shipped: ship() khi đã thu tiền
~~~

Trong sơ đồ, **Draft** nghĩa là bản nháp, **Confirmed** là đã xác nhận, và **Shipped** là đã bàn giao cho đơn vị vận chuyển. Ví dụ cố ý không mô tả hủy đơn, trả hàng hay hoàn tiền; ở hệ thống thực, những nhánh đó cần quy tắc và test riêng. Vòng đời không chỉ là enum: **chuyển trạng thái nào được phép, cần điều kiện gì và tạo tác dụng phụ gì** cũng thuộc hợp đồng.

### 2.2. Bất biến: điều gì phải luôn đúng ở trạng thái hợp lệ?

**Bất biến** là một mệnh đề phải đúng với mọi trạng thái hợp lệ mà hệ thống cho phép quan sát hoặc lưu lại, ví dụ:

- **Nếu đơn đã giao thì thanh toán phải ở trạng thái đã thu tiền.**
- **Nếu thanh toán đã thu thì số tiền đã thu phải bằng tổng cần thu** trong chính sách ví dụ.
- **Nếu đơn ở trạng thái nháp thì chưa thể có thanh toán được ủy quyền hoặc thu tiền.**
- **Mã vận đơn chỉ có khi đơn đã giao**; đơn đã giao phải có mã vận đơn không rỗng.
- **Không được thu tiền hai lần** qua cùng một chuyển tiếp trong mô hình đơn giản.

Điều kiện phải dựa trên quy tắc nghiệp vụ thực tế. Một số doanh nghiệp cho phép giao hàng rồi thu tiền khi nhận (**COD**); khi đó bất biến “giao hàng phải thu tiền trước” không phù hợp. Ta cần xác minh ngữ cảnh trước khi mã hóa bất biến.

### 2.3. Quyền sở hữu trạng thái: ai được quyết định việc thay đổi?

Một trường dữ liệu có thể nằm trong bảng database, hiển thị trên dashboard và được gửi trong event. Điều đó không có nghĩa mọi nơi đều được **tự quyết định** cập nhật nó.

**Chủ sở hữu trạng thái** là thành phần có trách nhiệm kiểm tra điều kiện và thực hiện chuyển tiếp hợp lệ. **Người lưu trữ** là thành phần đảm nhiệm ghi/đọc dữ liệu theo hợp đồng. **Người quan sát** là thành phần đọc một bản sao hay projection để hiển thị và báo cáo.

| Loại trách nhiệm | Ví dụ | Quyền được kỳ vọng |
| --- | --- | --- |
| Sở hữu quy tắc chuyển trạng thái | **Order** quyết định khi nào được đánh dấu đã giao | Kiểm tra bất biến rồi thay đổi trạng thái |
| Sở hữu một phần mô hình bên trong | **PaymentState** quản lý vòng đời thanh toán nội bộ | Cung cấp phép chuyển hợp lệ cho thành phần sở hữu tổng thể |
| Lưu và nạp lại | **OrderRepository** | Ghi/đọc ảnh chụp trạng thái theo hợp đồng, không tự sáng tác chính sách |
| Tích hợp bên ngoài | **PaymentGatewayAdapter** | Gọi cổng thanh toán, chuyển kết quả đáng tin tới luồng ứng dụng |
| Đọc để hiển thị | Báo cáo, màn hình, cache hoặc search index | Đọc trạng thái, không mặc nhiên là nguồn quyết định |

**Sở hữu** không đồng nghĩa nơi lưu dữ liệu vật lý. Một bảng có thể chứa nhiều trường của đối tượng, hoặc một đối tượng có thể được lưu qua nhiều bảng. Ranh giới quan trọng là **ai có quyền sửa theo quy tắc**, và điều gì phải được kiểm chứng khi một thay đổi được chấp nhận.

## 3. Vì sao Large Class khiến ranh giới này khó nhìn thấy?

Một lớp có thể lớn vì nhiều lý do: thực thể nghiệp vụ phức tạp, thuật toán dài, nhiều phương thức cùng bảo vệ một bất biến hoặc quá nhiều trách nhiệm bị gom lại. **Large Class là code smell**, không phải kết luận chắc chắn lớp sai. Cần xem:

1. Các nhóm dữ liệu và phương thức có **cùng lý do thay đổi** không?
2. Có nhiều nhóm trạng thái với **vòng đời riêng** không?
3. Những bất biến nào cần được kiểm tra **xuyên qua các nhóm trạng thái**?
4. Có trường nào đang được sửa từ nhiều nơi qua setter công khai hoặc cập nhật SQL trực tiếp không?
5. Khi một chính sách thay đổi, nhóm phải sửa bao nhiêu phương thức và module?

### 3.1. Ví dụ lớp ôm nhiều trạng thái

~~~ts
type OrderPhase = "draft" | "confirmed" | "shipped";
type PaymentPhase = "unpaid" | "authorized" | "captured";

class OrderRecord {
  status: OrderPhase = "draft";
  paymentStatus: PaymentPhase = "unpaid";
  capturedCents = 0;
  trackingNumber?: string;

  constructor(
    readonly id: string,
    readonly totalCents: number
  ) {}

  confirm(): void {
    if (this.status !== "draft") throw new Error("NOT_DRAFT");
    this.status = "confirmed";
  }

  capturePayment(): void {
    // Chỉ minh họa; thiếu điều kiện phải được ủy quyền trước.
    this.paymentStatus = "captured";
    this.capturedCents = this.totalCents;
  }

  markShipped(trackingNumber: string): void {
    if (this.paymentStatus !== "captured") {
      throw new Error("PAYMENT_NOT_CAPTURED");
    }
    this.trackingNumber = trackingNumber;
    this.status = "shipped";
  }
}
~~~

Trong ví dụ này các field trạng thái đều được công khai. Người gọi có thể ghi thẳng:

~~~ts
const order = new OrderRecord("ORDER-1", 10_000);
order.status = "shipped"; // Bỏ qua điều kiện thanh toán.
order.capturedCents = 0;  // Có thể mâu thuẫn với paymentStatus.
~~~

Đây là một mô hình có chủ ý **không an toàn** để minh họa vấn đề, chưa phải mẫu code để dùng trong sản phẩm. Việc có các method mang tên hợp lý vẫn không đủ khi caller có thể tự sửa field mà không qua quy tắc. Khi lớp phát triển thêm hoàn tiền, voucher, hóa đơn, tồn kho và email, người sửa phải hiểu nhiều nhóm trách nhiệm, khiến chi phí thay đổi tăng.

Tuy nhiên, **tách class đơn thuần chưa bảo đảm tốt hơn**. Nếu đem các field ra nhiều lớp rồi cho phép tất cả cùng cập nhật trạng thái, bất biến có thể càng khó kiểm soát.

## 4. Tách lớp sai cách: chia dữ liệu nhưng làm đứt quyền sở hữu

Giả sử một refactoring đổi hình thức từ một lớp lớn sang ba lớp nhỏ:

~~~ts
class PaymentInfo {
  phase: PaymentPhase = "unpaid";
  capturedCents = 0;
}

class ShipmentInfo {
  trackingNumber?: string;
}

class SplitOrder {
  phase: OrderPhase = "draft";
  readonly payment = new PaymentInfo();
  readonly shipment = new ShipmentInfo();
}

const split = new SplitOrder();
split.phase = "shipped";
split.shipment.trackingNumber = "TRACK-1";
// Đơn đã giao nhưng payment.phase vẫn là "unpaid".
~~~

Số field trong **SplitOrder** giảm, nhưng **không ai giữ bất biến xuyên các phần**. Từ khóa **readonly** trên trường **payment** chỉ cản việc gán lại tham chiếu trong TypeScript; nó **không khiến các thuộc tính của PaymentInfo bất biến**. Người gọi vẫn có thể sửa **split.payment.phase** nếu cần.

Phân mảnh như vậy có thể gây những vấn đề:

| Tín hiệu sau khi tách | Hậu quả tiềm ẩn |
| --- | --- |
| Các object con có setter công khai | Caller vượt qua kiểm tra của đối tượng tổng thể |
| Mỗi phần có API thay đổi trạng thái riêng nhưng không biết điều kiện liên quan | Một phần hợp lệ riêng lẻ nhưng toàn đơn hàng không hợp lệ |
| Hai nơi cùng lưu trạng thái **isPaid** hoặc **paymentStatus** | Nguồn sự thật trùng lặp, có thể lệch nhau |
| Dữ liệu bị tách thành nhiều bảng nhưng không có kế hoạch transaction | Có thể ghi thành công một nửa chuyển trạng thái |
| Repository hoặc adapter tự gán trạng thái theo response HTTP | Logic nghiệp vụ bị đặt ở tầng tích hợp |
| Hàm cũ bị xóa nhưng nhiều caller chuyển sang trực tiếp sửa child object | Diện tác động mở rộng; thay chính sách cần cập nhật nhiều nơi |

Đây là lý do phải kiểm chứng **vòng đời và quyền sở hữu trạng thái sau Extract Class**, chứ không chỉ xem sơ đồ class hoặc số dòng đã giảm.

## 5. Chọn ranh giới trách nhiệm: ai điều phối, ai giữ quy tắc?

Trong mô hình ví dụ, thanh toán có vòng đời riêng **unpaid → authorized → captured**. Một đối tượng **PaymentState** có thể đóng gói các quy tắc của vòng đời đó. Nhưng có một bất biến vượt qua ranh giới thanh toán: **không được giao đơn nếu chưa thu tiền**. Vì vậy, thành phần **Order** vẫn phải quyết định việc chuyển trạng thái giao hàng.

Lựa chọn minh họa là giữ **Order làm điểm kiểm soát nhất quán (aggregate root)**, còn **PaymentState** là một thành phần nội bộ, không cho caller tùy ý thay đổi qua tham chiếu công khai. Cách chia này không mặc định áp dụng mọi hệ thống: nếu thanh toán có vòng đời độc lập, xử lý bất đồng bộ và quy mô lớn, **Payment** có thể cần trở thành aggregate riêng với chính sách nhất quán liên aggregate và cơ chế bù trừ.

### 5.1. Vòng đời được phép trong ví dụ

~~~mermaid
flowchart LR
    A["Order: draft"] -->|"confirm"| B["Order: confirmed"]
    B -->|"authorize payment"| C["Payment: authorized"]
    C -->|"capture đủ tiền"| D["Payment: captured"]
    D -->|"ship có mã vận đơn"| E["Order: shipped"]
~~~

Các trạng thái **Order** và **Payment** là hai chiều trạng thái của cùng mô hình, không phải một enum chung nối thẳng nhau. Sơ đồ làm nổi bật điều kiện bắt buộc: **phải xác nhận đơn, ủy quyền rồi thu đủ tiền trước khi giao**. Ví dụ chưa xử lý hủy hoặc refund; mọi mở rộng như thế cần thêm chuyển tiếp hợp lệ và test.

### 5.2. Bản triển khai tham khảo: trạng thái nội bộ được đóng gói

Đoạn TypeScript dưới đây là ví dụ miền nghiệp vụ thuần, không gọi database hay cổng thanh toán. Những thao tác ở bên ngoài phải được ứng dụng điều phối và xác minh riêng.

~~~ts
type OrderPhase = "draft" | "confirmed" | "shipped";
type PaymentPhase = "unpaid" | "authorized" | "captured";

type OrderSnapshot = Readonly<{
  id: string;
  totalCents: number;
  status: OrderPhase;
  paymentStatus: PaymentPhase;
  capturedCents: number;
  trackingNumber?: string;
}>;

class PaymentState {
  private constructor(
    private readonly phase: PaymentPhase,
    private readonly captured: number
  ) {}

  static unpaid(): PaymentState {
    return new PaymentState("unpaid", 0);
  }

  static restore(
    phase: PaymentPhase,
    capturedCents: number,
    totalCents: number
  ): PaymentState {
    if (!["unpaid", "authorized", "captured"].includes(phase)) {
      throw new Error("INVALID_PAYMENT_PHASE");
    }
    if (phase === "captured" && capturedCents !== totalCents) {
      throw new Error("CAPTURE_AMOUNT_MISMATCH");
    }
    if (phase !== "captured" && capturedCents !== 0) {
      throw new Error("UNCAPTURED_AMOUNT_MUST_BE_ZERO");
    }
    return new PaymentState(phase, capturedCents);
  }

  authorize(): PaymentState {
    if (this.phase !== "unpaid") {
      throw new Error("PAYMENT_NOT_UNPAID");
    }
    return new PaymentState("authorized", 0);
  }

  capture(amountCents: number, orderTotalCents: number): PaymentState {
    if (this.phase !== "authorized") {
      throw new Error("PAYMENT_NOT_AUTHORIZED");
    }
    if (amountCents !== orderTotalCents) {
      throw new Error("CAPTURE_AMOUNT_MISMATCH");
    }
    return new PaymentState("captured", amountCents);
  }

  get status(): PaymentPhase {
    return this.phase;
  }

  get capturedCents(): number {
    return this.captured;
  }
}

function assertSnapshotInvariant(s: OrderSnapshot): void {
  if (!["draft", "confirmed", "shipped"].includes(s.status)) {
    throw new Error("INVALID_ORDER_PHASE");
  }
  if (s.status === "draft" && s.paymentStatus !== "unpaid") {
    throw new Error("DRAFT_CANNOT_HAVE_PAYMENT");
  }
  if (s.status === "shipped") {
    if (s.paymentStatus !== "captured") {
      throw new Error("SHIPPED_REQUIRES_CAPTURED");
    }
    if (!s.trackingNumber?.trim()) {
      throw new Error("SHIPPED_REQUIRES_TRACKING");
    }
  } else if (s.trackingNumber !== undefined) {
    throw new Error("TRACKING_REQUIRES_SHIPPED");
  }
}

class Order {
  private phase: OrderPhase = "draft";
  private payment: PaymentState = PaymentState.unpaid();
  private trackingNumber?: string;

  constructor(
    readonly id: string,
    readonly totalCents: number
  ) {
    if (!id.trim()) throw new Error("INVALID_ORDER_ID");
    if (!Number.isSafeInteger(totalCents) || totalCents < 0) {
      throw new Error("INVALID_TOTAL");
    }
  }

  confirm(): void {
    if (this.phase !== "draft") throw new Error("ORDER_NOT_DRAFT");
    this.phase = "confirmed";
  }

  authorizePayment(): void {
    if (this.phase !== "confirmed") {
      throw new Error("ORDER_NOT_CONFIRMED");
    }
    this.payment = this.payment.authorize();
  }

  capturePayment(amountCents: number): void {
    if (this.phase !== "confirmed") {
      throw new Error("ORDER_NOT_CONFIRMED");
    }
    this.payment = this.payment.capture(amountCents, this.totalCents);
  }

  ship(trackingNumber: string): void {
    if (this.phase !== "confirmed") {
      throw new Error("ORDER_NOT_CONFIRMED");
    }
    if (this.payment.status !== "captured") {
      throw new Error("PAYMENT_NOT_CAPTURED");
    }
    if (!trackingNumber.trim()) throw new Error("INVALID_TRACKING");

    this.trackingNumber = trackingNumber;
    this.phase = "shipped";
  }

  snapshot(): OrderSnapshot {
    return {
      id: this.id,
      totalCents: this.totalCents,
      status: this.phase,
      paymentStatus: this.payment.status,
      capturedCents: this.payment.capturedCents,
      trackingNumber: this.trackingNumber
    };
  }

  static restore(snapshot: OrderSnapshot): Order {
    // Đầu vào từ persistence cần được parse và kiểm tra schema trước.
    assertSnapshotInvariant(snapshot);
    const order = new Order(snapshot.id, snapshot.totalCents);
    order.payment = PaymentState.restore(
      snapshot.paymentStatus,
      snapshot.capturedCents,
      snapshot.totalCents
    );
    order.phase = snapshot.status;
    order.trackingNumber = snapshot.trackingNumber;
    return order;
  }
}
~~~

Ở đây, **PaymentState** trả về **giá trị mới** sau chuyển tiếp, tránh tình trạng code ngoài sửa trạng thái nội bộ theo thứ tự tùy ý. **Order** chịu trách nhiệm gọi chuyển tiếp ở thời điểm hợp lệ và giữ bất biến liên quan đến đơn hàng. Không có setter công khai cho **phase**, **payment** hoặc **trackingNumber**.

**Order.snapshot()** trả về các giá trị nguyên thủy qua một object mới. Consumer có thể sửa object snapshot mà không sửa được đối tượng Order đang quản lý. Từ khóa **readonly** trong TypeScript là bảo vệ ở thời điểm kiểm tra kiểu, không phải cơ chế kiểm soát truy cập ở runtime cho tất cả đường đi; với dữ liệu từ JSON, reflection hoặc JavaScript không tuân kiểu, vẫn cần xác thực tại biên.

**Order.restore()** không chỉ gán lại các field. Nó kiểm tra bất biến của ảnh chụp đơn hàng và bất biến nội bộ của PaymentState. Khi bổ sung nhánh **hủy**, **hoàn tiền** hoặc **thanh toán nhiều lần**, cần mở rộng mô hình, phép chuyển và test tương ứng; không được chỉ thêm giá trị enum rồi bỏ qua các điều kiện hợp lệ.

### 5.3. Độ gắn kết sau khi tách được cải thiện ở đâu?

| Trách nhiệm | Chủ sở hữu trong thiết kế minh họa | Cách thay đổi hợp lệ |
| --- | --- | --- |
| Số tiền phải thanh toán của đơn | Quy tắc tính giá tạo ra **totalCents** trước khi khởi tạo Order | Cập nhật chính sách giá và test trước khi tạo đơn |
| Trạng thái nháp/xác nhận/giao | **Order** | **confirm()**, **ship()** với điều kiện rõ |
| Trạng thái ủy quyền/thu tiền | **PaymentState**, dưới sự điều phối của **Order** | **authorizePayment()**, **capturePayment()** qua Order |
| Quy tắc “chưa thu đủ không được giao” | **Order** | Kiểm tra trước **ship()** |
| Chi tiết SQL, ánh xạ bản ghi | Repository/adapter | Ghi và nạp snapshot; phải tôn trọng hợp đồng |
| Thực hiện thu tiền ở cổng thanh toán | Application service cùng payment adapter | Kết hợp kết quả giao dịch bên ngoài với chuyển tiếp trong domain |

Đây là cách tổ chức theo **quyền sở hữu quyết định**, không phải chỉ chia mỗi nhóm field thành một class. PaymentState giữ được logic riêng của nó, trong khi Order vẫn kiểm soát các quy tắc xuyên ranh giới.

## 6. Kiểm chứng vòng đời sau khi thay đổi cấu trúc

Chuyển trạng thái phải được xét cả **đường đi hợp lệ** và **đường đi bị cấm**. Với ví dụ trên:

| Trạng thái ban đầu | Thao tác | Kết quả cần giữ |
| --- | --- | --- |
| Order nháp, payment chưa ủy quyền | **confirm()** | Order chuyển sang confirmed |
| Order nháp | **authorizePayment()** | Bị từ chối vì đơn chưa xác nhận |
| Order confirmed, payment unpaid | **capturePayment(total)** | Bị từ chối vì chưa authorize |
| Order confirmed, payment unpaid | **authorizePayment()** | Payment chuyển sang authorized |
| Payment authorized | **capturePayment(total khác số phải thu)** | Bị từ chối; trạng thái không đổi |
| Payment authorized | **capturePayment(total đúng)** | Payment chuyển sang captured, số tiền thu bằng total |
| Order confirmed, payment chưa captured | **ship(mã vận đơn)** | Bị từ chối |
| Order confirmed, payment captured | **ship(mã hợp lệ)** | Order chuyển sang shipped |
| Order shipped | **ship() lần nữa** hoặc **capturePayment() lần nữa** | Bị từ chối trong mô hình hiện tại |
| Order shipped | **restore snapshot thiếu mã vận đơn** | Bị từ chối khi nạp dữ liệu |

Kiểm chứng còn bao gồm **sự không thay đổi**: một thao tác bị từ chối không được để lại nửa phần trạng thái mới. Nếu **capturePayment** phát hiện sai số tiền, payment vẫn phải ở trạng thái authorized, capturedCents vẫn bằng 0.

### 6.1. Unit test cho hành vi của aggregate

Đoạn kiểm thử dùng **node:assert/strict**, giả định các lớp **Order** và kiểu liên quan ở phần trước được import hoặc đặt cùng module test.

~~~ts
import assert from "node:assert/strict";

const order = new Order("ORDER-1", 10_000);

assert.throws(
  () => order.authorizePayment(),
  /ORDER_NOT_CONFIRMED/
);

order.confirm();
assert.throws(() => order.ship("TRACK-1"), /PAYMENT_NOT_CAPTURED/);
assert.throws(
  () => order.capturePayment(10_000),
  /PAYMENT_NOT_AUTHORIZED/
);

order.authorizePayment();
assert.throws(
  () => order.capturePayment(9_000),
  /CAPTURE_AMOUNT_MISMATCH/
);
assert.equal(order.snapshot().paymentStatus, "authorized");
assert.equal(order.snapshot().capturedCents, 0);

order.capturePayment(10_000);
order.ship("TRACK-1");
assert.deepEqual(order.snapshot(), {
  id: "ORDER-1",
  totalCents: 10_000,
  status: "shipped",
  paymentStatus: "captured",
  capturedCents: 10_000,
  trackingNumber: "TRACK-1"
});

assert.throws(
  () => order.capturePayment(10_000),
  /ORDER_NOT_CONFIRMED/
);
~~~

Test cho thấy kết quả của các chuyển tiếp qua giao diện **Order**. Đây là test ở cấp domain, chưa chứng minh tích hợp cổng thanh toán hoặc database đúng; những phần đó cần kiểm tra riêng.

### 6.2. Test bất biến khi khôi phục dữ liệu

Refactoring từ lớp lớn sang các đối tượng lồng nhau thường kéo theo thay đổi trong serializer, ORM hoặc ánh xạ database. **Dữ liệu không hợp lệ có thể đi vòng qua constructor** nếu adapter trực tiếp gán field.

~~~ts
const shippedButUnpaid: OrderSnapshot = {
  id: "ORDER-2",
  totalCents: 10_000,
  status: "shipped",
  paymentStatus: "authorized",
  capturedCents: 0,
  trackingNumber: "TRACK-2"
};

assert.throws(
  () => Order.restore(shippedButUnpaid),
  /SHIPPED_REQUIRES_CAPTURED/
);

const paidWrongAmount: OrderSnapshot = {
  id: "ORDER-3",
  totalCents: 10_000,
  status: "confirmed",
  paymentStatus: "captured",
  capturedCents: 8_000
};

assert.throws(
  () => Order.restore(paidWrongAmount),
  /CAPTURE_AMOUNT_MISMATCH/
);
~~~

Cần phân biệt **kiểm tra kiểu/schema** với **kiểm tra bất biến nghiệp vụ**. JSON đến từ lưu trữ có thể chứa chuỗi sai kiểu, giá trị enum lạ, số âm hoặc thiếu field. Trước khi gọi **Order.restore()**, tầng nạp dữ liệu cần parse, kiểm tra kiểu và version schema. Sau đó domain tiếp tục kiểm tra các quan hệ xuyên field.

### 6.3. Characterization test trước refactoring

Trước khi di chuyển trạng thái, có thể hệ thống cũ có những hành vi không được mô tả rõ, chẳng hạn cho phép xác nhận lại đơn hoặc tạm giữ tiền khi chưa xác nhận. **Characterization test** giúp ghi lại hành vi hiện tại để tránh thay đổi âm thầm.

Tuy nhiên, nếu hành vi cũ vốn là bug hoặc vi phạm quy tắc đã được thống nhất, không nên coi nó là yêu cầu phải duy trì mãi mãi. Hãy phân biệt rõ:

- **Refactoring thuần:** đổi cấu trúc và quyền sở hữu mã, giữ hành vi đã chấp nhận.
- **Thay đổi nghiệp vụ hoặc sửa bug:** thay đổi những chuyển trạng thái được phép, phải có quyết định và test kỳ vọng mới.

Việc trộn cả hai trong một PR dễ khiến người review không biết lỗi đến từ cấu trúc mới hay chính sách mới.

## 7. Kiểm chứng quyền sở hữu trạng thái trong toàn hệ thống

Tách lớp chỉ là một phần của thay đổi. Cần tìm mọi **đường ghi trạng thái**, kể cả không đi qua các phương thức domain:

1. HTTP endpoint hoặc controller có tự gán field trạng thái không?
2. Repository có cập nhật **status** bằng SQL trực tiếp theo tham số caller không?
3. ORM có tạo object rồi gán từng field, bỏ qua factory kiểm chứng không?
4. Background job hoặc event handler có thể tự set trạng thái sang **shipped** không?
5. Dịch vụ thanh toán có ghi độc lập **isPaid**, **capturedCents**, **paymentStatus** hay không?
6. Cache/reporting projection có bị dùng nhầm như nguồn sự thật cho quyết định quan trọng không?

### 7.1. Phân biệt nguồn sự thật với bản sao phục vụ đọc

Một dashboard có thể lưu field **paymentStatus** để tìm kiếm nhanh; đó có thể là **projection**, không phải nguồn quyết định thanh toán. Nếu projection chậm cập nhật, báo cáo có thể tạm hiển thị dữ liệu cũ. Hành vi quyết định giao hàng cần dựa trên nguồn trạng thái **đáng tin theo quy tắc nghiệp vụ**, không tự dựa vào bản sao có thể trễ nếu hệ thống đòi nhất quán mạnh.

Nếu thanh toán do một dịch vụ khác quản lý, chính sách **ai sở hữu trạng thái captured** cần được định nghĩa tại ranh giới dịch vụ: có thể Order nhận một sự kiện thanh toán đã xác thực và chuyển trạng thái địa phương; hoặc giao hàng phải kiểm chứng với nguồn thanh toán. Lựa chọn tùy yêu cầu nhất quán, độ trễ và khả năng phục hồi.

### 7.2. Không để adapter quyết định hộ domain

Một anti-pattern là để adapter làm:

~~~ts
// Mã minh họa điều cần tránh, không phải API của Order ở phần trước.
await paymentGateway.capture(orderId, amountCents);
await database.execute(
  "UPDATE orders SET status = 'shipped' WHERE id = ?",
  [orderId]
);
~~~

Thu tiền và giao hàng là **hai quyết định nghiệp vụ khác nhau**. Thành công của lệnh capture không có nghĩa đơn được phép giao ngay, cũng không bảo đảm đơn đã sẵn sàng vận chuyển. Đoạn code còn bỏ qua kiểm tra trạng thái, mã vận đơn, cạnh tranh cập nhật và lỗi giữa hai thao tác.

Cách tiếp cận tốt hơn là để **luồng ứng dụng** nhận kết quả từ adapter, nạp aggregate, yêu cầu aggregate thực hiện chuyển tiếp có kiểm tra rồi lưu với cơ chế nhất quán phù hợp. Luồng tích hợp vẫn phải giải quyết giao dịch phân tán, idempotency và việc cập nhật thất bại; chỉ đưa logic vào domain không làm những vấn đề đó tự biến mất.

## 8. Transaction và cập nhật đồng thời: bất biến ở bộ nhớ chưa đủ

Ví dụ **Order** phía trên kiểm chứng các bước trên một object trong bộ nhớ. Nhưng hai yêu cầu có thể đọc cùng trạng thái cũ, thay đổi theo hai đường khác nhau và ghi đè nhau. Hoặc gateway đã thu tiền thành công nhưng lưu trạng thái Order lại thất bại.

### 8.1. Lost update và optimistic concurrency

Giả sử worker A và B cùng đọc phiên bản đơn hàng số 7. Worker A cập nhật trạng thái giao hàng; worker B ghi một bản sao cũ của đơn, khiến thay đổi của A mất đi. **Optimistic locking** thường dùng version để ngăn bản ghi cũ ghi đè:

~~~sql
-- Minh họa ý tưởng: chỉ cập nhật nếu version vẫn là bản đã đọc.
UPDATE orders
SET state_json = :new_state,
    version = version + 1
WHERE id = :order_id
  AND version = :expected_version;
~~~

Nếu số hàng cập nhật bằng **0**, ứng dụng phải xử lý xung đột, thường bằng cách nạp trạng thái mới rồi đánh giá lại chuyển tiếp. Không thể mặc nhiên retry cùng một lệnh ghi cũ, vì tiền đề nghiệp vụ có thể đã thay đổi. Cú pháp placeholder và ánh xạ JSON tùy database; đây là mô hình khái niệm, không phải script migration có thể dùng trực tiếp.

### 8.2. Bất biến trong transaction

Nếu nhiều bảng phải được ghi để thể hiện **một chuyển tiếp nguyên tử** trong cùng database, cần một ranh giới transaction phù hợp. Chia state thành **orders**, **payments** và **shipments** không có nghĩa có thể ghi từng bảng độc lập mà không xem lại bất biến. Khi chuyển dữ liệu từ một bảng sang nhiều bảng, cần xác định **những dữ liệu nào phải nhất quán ngay lúc commit**.

Khi nhiều service và cổng thanh toán tham gia, một transaction database đơn lẻ thường không bao phủ tất cả. Ứng dụng có thể cần **idempotency key**, ghi nhận kết quả capture, **transactional outbox**, cơ chế retry/reconciliation hoặc quy trình bù trừ tùy hợp đồng. Việc đó thuộc thiết kế toàn luồng, phải được kiểm chứng riêng.

### 8.3. Phân biệt bất biến mạnh và quy tắc nhất quán cuối cùng

| Loại điều kiện | Kỳ vọng nhất quán | Ví dụ |
| --- | --- | --- |
| Bất biến nội bộ một aggregate | Phải đúng sau mỗi chuyển tiếp đã được chấp nhận | Order shipped cần payment captured theo chính sách ví dụ |
| Bất biến cần transaction trong một database | Các ghi liên quan cùng thành công hoặc rollback | Ghi phiên bản trạng thái Order và bản ghi sự kiện trong outbox |
| Quy tắc liên hệ thống | Có thể cần cơ chế bù, retry và thời hạn đồng bộ | Gateway đã capture, ứng dụng chờ xác nhận và ghi trạng thái nội bộ |
| Projection phục vụ đọc | Có thể trễ nếu nghiệp vụ cho phép | Search index hoặc dashboard cập nhật sau event |

Không nên viết một bất biến đòi **nhất quán tức thời** rồi triển khai bằng cơ chế **nhất quán cuối cùng** mà không thiết kế trạng thái trung gian. Ví dụ, “giao hàng khi đã có bằng chứng thu tiền được xác thực” có thể cần trạng thái chờ và một hợp đồng xác nhận sự kiện rõ ràng.

## 9. Lưu trữ và migration sau khi Extract Class

Một lần Extract Class có thể chỉ thay đổi cấu trúc object trong code mà **không đổi schema**. Ngược lại, nếu chuyển thành entity hoặc aggregate riêng, có thể cần migration, API mới và chiến lược đồng bộ dữ liệu. Hãy kiểm tra:

| Câu hỏi kiểm chứng | Rủi ro nếu bỏ qua |
| --- | --- |
| Bản ghi cũ có thể nạp vào thiết kế mới không? | Trạng thái thiếu trường, enum cũ hoặc default sai khiến hệ thống từ chối đơn hợp lệ |
| Trạng thái nào trước đây được phép nhưng nay bị cấm? | Đổi hành vi ngoài ý muốn, không đơn thuần là refactoring |
| Có nhiều nguồn ghi field cũ và mới không? | Hai bản sao dữ liệu lệch nhau |
| Có cần thay đổi schema hay serialization không? | Client/API cũ hoặc consumer event mất tương thích |
| Có cơ chế version và xử lý xung đột không? | Ghi đè trạng thái trong cập nhật đồng thời |
| Có test với mẫu dữ liệu cũ và bản ghi lỗi không? | Chỉ test tạo object mới bỏ sót lỗi sau deploy |

Một kế hoạch chuyển đổi có thể gồm: ghi nhận **schema phiên bản hiện tại**, thống kê các trạng thái dữ liệu thực, xây bộ chuyển đổi có kiểm chứng, thử trên dữ liệu đại diện, triển khai tương thích theo giai đoạn và loại bỏ đường ghi cũ sau khi không còn consumer cần nó. Nếu phát hiện bản ghi cũ vi phạm bất biến mới, phải **điều tra nguồn gốc và quyết định nghiệp vụ** để sửa dữ liệu hoặc hỗ trợ trạng thái cũ; không nên âm thầm ép về trạng thái mặc định.

### 9.1. Cẩn trọng với API trả đối tượng con

API như **order.payment** trả thẳng object mutable sẽ khiến caller có thể bypass các điều kiện kiểm tra. Trả snapshot chỉ đọc, query method hoặc một view model bất biến thường an toàn hơn. Nếu cần một đối tượng con tự quyết định chuyển tiếp, phải làm rõ nó có thật sự là **aggregate riêng**, ai nắm giao dịch và quy tắc xuyên aggregate sẽ được duy trì thế nào.

## 10. Đo chất lượng refactoring bằng bằng chứng

Lớp sau khi tách có thể ít method hơn nhưng toàn hệ thống lại khó thay đổi hơn. Cần so sánh theo những kịch bản thay đổi thật:

| Bằng chứng | Câu hỏi muốn trả lời | Giới hạn |
| --- | --- | --- |
| Nhóm method/field liên quan | Các thành viên của lớp có cùng trách nhiệm và lý do thay đổi không? | Số thành viên nhiều không tự chứng minh Large Class xấu |
| Số nơi có quyền ghi trạng thái | Có bao nhiêu đường bypass quy tắc chuyển trạng thái? | ORM và reflection có thể yêu cầu cơ chế nội bộ riêng |
| Thay đổi cùng nhau trong commit/PR | Một quyết định có đang bị rải ở nhiều lớp không? | PR lớn có thể chứa nhiều yêu cầu, cần đọc ngữ cảnh |
| Số chuyển tiếp bị kiểm tra và test | Các đường đi hợp lệ/bị cấm có được bảo vệ không? | Test đầy đủ state machine chưa thay thế integration test |
| Số invariant bị vi phạm trong dữ liệu hoặc sự cố | Ranh giới mới có làm giảm lỗi trạng thái không? | Phụ thuộc chất lượng quan sát và mức tải |
| Phạm vi sửa cho một chính sách | Đổi quy tắc giao hàng cần sửa bao nhiêu lớp không liên quan? | Một thay đổi có thể hợp lý khi sửa nhiều adapter/test |
| Review và thời gian khắc phục | Người sửa có hiểu nhanh nơi sở hữu quyết định không? | Bị ảnh hưởng bởi thành viên, công cụ và độ khó yêu cầu |

Các chỉ số như **LOC**, **LCOM/cohesion**, số dependency hoặc cyclomatic complexity giúp ưu tiên nơi xem xét, **không phải ngưỡng tự động để chia lớp**. Nếu sau Extract Class xuất hiện nhiều setter công khai hoặc cần sửa cả Order, Payment, Shipment cho một quy tắc nhỏ, hãy điều tra xem quyền sở hữu có bị phân tán.

## 11. Liên hệ với các code smell khác

| Code smell | Tín hiệu liên quan đến trạng thái sau thay đổi | Hướng kiểm chứng |
| --- | --- | --- |
| **Large Class** | Một lớp sở hữu nhiều nhóm trạng thái có lý do thay đổi riêng | Có thể Extract Class mà vẫn giữ bất biến xuyên nhóm không? |
| **Long Method** | Một phương thức chuyển trạng thái dài và nhiều nhánh | Trích logic có làm rõ chính sách hay giấu thứ tự cập nhật vào helper không? |
| **Duplicate Code** | Nhiều service tự kiểm tra “đã thanh toán chưa” bằng công thức khác nhau | Những nơi đó có dùng cùng một quy tắc không, ai là nguồn sở hữu? |
| **Feature Envy** | Service khác đọc sâu payment fields để tự quyết định ship | Có nên đặt quyết định ở Order hoặc đối tượng sở hữu bất biến không? |
| **Shotgun Surgery** | Đổi một trạng thái phải cập nhật nhiều setter, mapper, handler | Trạng thái có đang bị nhiều nơi cùng quyết định không? |

Ví dụ **Feature Envy** không chỉ là “method dùng nhiều field của object khác”. Nếu phương thức kiểm tra đủ điều kiện giao hàng ở tầng controller liên tục đọc **payment.phase**, **payment.amount**, **order.phase** và tự quyết định trạng thái, có thể nó đang nắm quy tắc mà **Order** nên sở hữu. Nhưng nếu đó là một use case điều phối nhiều aggregate độc lập, truy cập các hợp đồng của chúng có thể là trách nhiệm hợp lý. Cần nhìn ngữ cảnh trước khi Move Method.

## 12. Quy trình thực hành kiểm chứng sau thay đổi

1. **Ghi rõ trách nhiệm và quy tắc hiện tại.** Xác định lớp có những nhóm trạng thái nào, thay đổi vì lý do gì, ai là chủ thể nghiệp vụ quyết định từng quy tắc.
2. **Vẽ state machine.** Liệt kê trạng thái, chuyển tiếp, guard, side effect và điểm kết thúc; đánh dấu chuyển tiếp bị cấm và đường hồi phục sau lỗi.
3. **Liệt kê bất biến.** Gồm điều kiện nội bộ mỗi thành phần và điều kiện xuyên thành phần. Kiểm tra ngữ cảnh đặc thù như COD, refund hoặc thanh toán nhiều đợt.
4. **Xác định nguồn ghi trạng thái.** Tìm setter, SQL, ORM, batch job, event handler và API; đánh dấu nguồn sự thật và projection.
5. **Viết test cho hành vi hiện tại.** Gồm đường hợp lệ, đường không hợp lệ, phục hồi dữ liệu, tính lặp lại và các trường hợp biên. Giữ test đặc trưng nếu behavior hiện tại chưa có tài liệu.
6. **Thực hiện thay đổi nhỏ.** Tách đối tượng hoặc chuyển method có cùng trách nhiệm; giới hạn quyền sửa, tạo API chuyển trạng thái, kiểm tra lại thứ tự tác dụng phụ.
7. **Kiểm tra persistence và concurrency.** Test snapshot cũ, giao dịch nhiều bảng, version conflict và luồng event/gateway nếu có.
8. **Đọc lại như reviewer.** Với một yêu cầu đổi chính sách, người sửa có biết nơi sở hữu quyết định, các invariant cần bảo vệ và những test phải chạy không?
9. **Theo dõi sau triển khai.** So sánh lỗi trạng thái, phạm vi sửa, thời gian review và những đường ghi bypass còn tồn tại. Điều chỉnh khi bằng chứng cho thấy ranh giới mới chưa hiệu quả.

### Checklist tối thiểu trước khi chốt refactoring

- Mọi chuyển trạng thái được chấp nhận có tiền điều kiện và hậu điều kiện rõ.
- Không có đường ghi trạng thái ngoài chủ sở hữu đã được phép mà bỏ qua bất biến.
- Các giá trị không hợp lệ và snapshot không nhất quán bị từ chối hoặc được xử lý theo chính sách rõ ràng.
- Việc chuyển trạng thái không vô tình đổi thứ tự side effect hay ranh giới transaction.
- Có test cho đường đi hợp lệ, bị từ chối, dữ liệu cũ và đồng thời tại những chỗ rủi ro.
- Hệ thống ngoài và consumer vẫn tương thích, hoặc thay đổi hợp đồng được quản lý rõ.

## 13. Bài tập tình huống và lời giải gợi ý

### Bài 1: Tách Payment thành một lớp riêng đã đủ chưa?

Một lớp **Order** có **status**, **paymentStatus**, **capturedCents** và **trackingNumber**. Sau khi Extract Class, **Payment** có setter công khai **setCaptured(true)**, còn **Order.ship()** chỉ kiểm tra **payment.isCaptured**.

**Gợi ý:** Chưa đủ. Bên ngoài có thể gọi setter mà không có bằng chứng giao dịch thu tiền. Cần làm rõ nguồn xác nhận capture, ai có quyền chuyển Payment sang captured, số tiền và idempotency, rồi kiểm tra tính nhất quán với Order. Có thể để Order điều phối PaymentState nội bộ hoặc tách Payment thành aggregate riêng với hợp đồng sự kiện đã xác thực, tùy ranh giới hệ thống.

### Bài 2: Vì sao dữ liệu cũ cần được kiểm thử?

Trong schema cũ có bản ghi **status=shipped**, **paymentStatus=unpaid** do nghiệp vụ COD. Nhóm triển khai mới thêm bất biến “shipped phải captured”.

**Gợi ý:** Nếu chính sách mới **không cho phép COD**, đây là **thay đổi nghiệp vụ** cần xử lý các đơn cũ, dữ liệu và hệ thống liên quan; không thể coi là refactoring giữ nguyên hành vi. Nếu COD vẫn hợp lệ, bất biến phải có ngoại lệ hoặc một mô hình phương thức thanh toán phù hợp, kèm test. Đừng tự gán captured cho đơn cũ chỉ để qua kiểm tra.

### Bài 3: Hai worker cập nhật cùng một đơn

Worker A và B cùng nạp snapshot version 7. A đánh dấu giao hàng, B nạp thông tin tracking cũ rồi lưu lại. B ghi đè bản của A.

**Gợi ý:** Chỉ đóng gói object trong bộ nhớ không ngăn lost update. Sử dụng concurrency control trong persistence, chẳng hạn điều kiện **WHERE version = expectedVersion**. Khi có xung đột, cần nạp trạng thái mới và đánh giá lại phép chuyển, không ghi đè theo dữ liệu cũ.

### Bài 4: Có nên tách mọi nhóm field ra class riêng?

Một lớp **Subscription** có trạng thái gói, ngày hết hạn, giới hạn sử dụng và lịch sử gia hạn. Nhóm muốn tách mỗi field thành một class để làm lớp chính chỉ còn vài dòng.

**Gợi ý:** Không nên căn cứ số field. Cần tìm bất biến như “gia hạn phải điều chỉnh đúng ngày hết hạn” hoặc “giới hạn sử dụng thay đổi theo gói”; những trường liên quan có thể cần nằm gần nhau để bảo vệ cùng một quy tắc. Chỉ tách thành phần khi có **trách nhiệm hoặc vòng đời độc lập**, và thiết kế được cách giữ nhất quán.

### Bài 5: Thiết kế một bộ test

Với chính sách Order của ví dụ, hãy lập test cho các trường hợp: giao khi chưa thu tiền, capture sai số tiền, giao thành công, nạp bản ghi đã giao thiếu mã tracking, capture trùng, và hai request cùng cập nhật.

**Gợi ý:** Bốn trường hợp đầu và capture trùng có thể kiểm chứng ở domain/unit test hoặc test khôi phục. Trường hợp hai request cần **integration test** với repository thật hoặc môi trường mô phỏng giao dịch đồng thời. Cũng cần test với dữ liệu sai kiểu ở tầng parse schema và test kết quả capture từ gateway nếu toàn luồng thực tế có giao dịch bên ngoài.

## 14. Tổng kết

Khi xử lý **Large Class**, mục tiêu không phải đưa một nửa field sang một lớp mới. Thiết kế chỉ thực sự cải thiện khi **vòng đời trở nên rõ hơn, bất biến tiếp tục được giữ và quyền quyết định trạng thái có chủ sở hữu rõ ràng**. Một lớp nhỏ với setter công khai có thể nguy hiểm hơn một lớp lớn vẫn đóng gói đúng bất biến.

Sau refactoring, hãy kiểm tra cả **chuyển trạng thái hợp lệ và bị cấm, trạng thái trung gian, khôi phục từ dữ liệu cũ, transaction, concurrency và nguồn sự thật**. Dựa vào test, lịch sử thay đổi và chi phí bảo trì thực tế để đánh giá kết quả. **Extract Class, Move Method, Encapsulate Field** hay thay đổi ranh giới aggregate chỉ hữu ích khi giải quyết đúng vấn đề trách nhiệm đã được kiểm chứng, không phải để làm đẹp số dòng hoặc sơ đồ lớp.
