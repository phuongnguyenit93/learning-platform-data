# Tách truy vấn dữ liệu khỏi thao tác làm thay đổi trạng thái

Khi người dùng mở màn hình giỏ hàng, một lời gọi có tên `getCouponDiscount` có thể trông vô hại: nó chỉ cần trả về số tiền được giảm. Nhưng nếu hàm này đồng thời ghi nhận “mã đã sử dụng”, một lần tải lại trang, retry mạng hoặc thao tác xem trước cũng có thể tiêu thụ mã. Điều sai nằm không chỉ ở tên hàm mà ở **ranh giới trách nhiệm**: một câu hỏi về trạng thái hiện tại đã bí mật trở thành lệnh thay đổi trạng thái.

Đây là một tình huống tiêu biểu của code smell **Mutable Data (dữ liệu khả biến)**. Khi nhiều thành phần có thể đọc rồi tự ý ghi trạng thái, hành vi phụ thuộc thứ tự gọi, khó dự đoán và khó kiểm thử. Nguyên tắc **Command–Query Separation (CQS)** giúp làm rõ: một thao tác **truy vấn** có mục đích trả lời câu hỏi, còn một **lệnh** có mục đích thay đổi trạng thái theo những điều kiện đã được kiểm chứng.

Bài thuộc chương **Dữ liệu khả biến** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Ta sẽ nhận diện vấn đề từ ngữ cảnh, test và bằng chứng thay đổi; phân biệt truy vấn có tác động phụ ngoài dự kiến với lệnh nghiệp vụ đúng nghĩa; rồi chọn cách refactoring phù hợp mà không biến một cải tiến cục bộ thành cuộc viết lại kiến trúc. Những phân tích cũng liên hệ với **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích CQS, phân biệt **query** với **command** theo hợp đồng và hành vi quan sát được.
- Tìm các tác động phụ ẩn như cập nhật tồn kho, tiêu thụ voucher, gửi event, đổi trạng thái hay làm lộ tham chiếu dữ liệu mutable.
- Phân biệt CQS ở mức phương thức/API với **CQRS**, một lựa chọn kiến trúc rộng hơn, không bắt buộc áp dụng.
- Tách logic **xem trước hoặc kiểm tra** khỏi logic **ghi nhận/tiêu thụ** mà không vô tình đổi quy tắc nghiệp vụ.
- Nhận ra việc kiểm tra trước bằng query **không thay thế** kiểm tra có tính nguyên tử trong command.
- Viết test bảo vệ kết quả truy vấn, việc không ghi dữ liệu, xử lý lỗi, retry, idempotency và điều kiện cạnh tranh.
- Xem xét các ngoại lệ như cache, telemetry, audit log và khả năng thay đổi của dữ liệu bên ngoài để không hiểu CQS máy móc.
- Đánh giá khi nào nên dùng immutable snapshot, domain operation, command handler, transaction hoặc adapter thay vì chỉ đổi tên hàm.

## 2. Khái niệm: truy vấn trả lời, lệnh thay đổi

Trong mô hình đơn giản:

| Loại thao tác | Mục đích | Ví dụ | Kỳ vọng quan trọng |
| --- | --- | --- | --- |
| **Query (truy vấn)** | Cung cấp thông tin về trạng thái | `getOrderStatus`, `previewCoupon`, `calculateQuote` | Không chủ ý thay đổi trạng thái nghiệp vụ của đối tượng đang hỏi |
| **Command (lệnh)** | Yêu cầu một thay đổi trạng thái | `placeOrder`, `redeemCoupon`, `reserveStock` | Có hậu điều kiện, lỗi, quyền thực thi và cách xử lý gọi lại rõ ràng |
| **Pure calculation** | Tính kết quả chỉ từ input | `calculateDiscountVnd` | Không I/O hay biến đổi trạng thái bên ngoài; cùng input cho cùng kết quả |
| **Read model query** | Truy vấn dữ liệu được tổng hợp sẵn | `getCustomerOrderHistory` | Trả về góc nhìn dữ liệu; tính nhất quán phải được mô tả |

**Không phải mọi query đều là hàm thuần.** Một query thường đọc database, clock, cache hoặc service bên ngoài; trạng thái nguồn có thể thay đổi giữa hai lần gọi nên kết quả cũng có thể khác. CQS chủ yếu nói rằng bản thân **hành động đặt câu hỏi** không được bí mật tạo ra thay đổi nghiệp vụ mà người gọi không kỳ vọng.

**Không phải mọi command đều không được trả dữ liệu.** Trong cách diễn giải CQS nghiêm ngặt, command không được dùng như query. Trong API thực tế, `placeOrder` có thể trả `orderId`, trạng thái thực thi hoặc biên nhận để caller biết kết quả. Quan trọng là API vẫn diễn đạt rõ **đây là một hành động có tác động phụ**, không phải một phép đọc vô hại.

### 2.1. “Thay đổi trạng thái” là trạng thái nào?

Cần phân biệt:

- **Trạng thái nghiệp vụ:** số lượt dùng voucher, số lượng tồn kho, trạng thái đơn, số dư ví, quyền truy cập, hàng đợi gửi thông báo.
- **Tác động kỹ thuật phụ trợ:** log, metric, cache làm ấm, trace span.
- **Trạng thái cục bộ tạm thời:** biến local dùng để tính kết quả.
- **Trạng thái hiển thị:** UI ghi nhận một lần xem trang, cuộn hoặc nhập liệu.

Một phép query có thể ghi metric trong thực tế mà vẫn được xem là truy vấn theo hợp đồng nghiệp vụ. Tuy nhiên, nếu “đếm lượt xem” trở thành điều kiện định giá, xếp hạng hoặc quyền sử dụng, đây đã là **thay đổi trạng thái có ý nghĩa nghiệp vụ**. Khi đó cần mô tả riêng hành động ghi nhận lượt xem và tính tác động của retry.

### 2.2. CQS khác CQRS

- **CQS:** nguyên tắc tách vai trò của một thao tác: hỏi thông tin hoặc ra lệnh thay đổi.
- **CQRS (Command Query Responsibility Segregation):** cách tổ chức kiến trúc có thể tách mô hình/handler ghi và đọc, đôi khi tách cả storage hoặc pipeline sự kiện.

Một hệ thống có thể tuân thủ CQS bằng vài hàm đơn giản trong cùng một ứng dụng và cùng database. **Không cần** áp dụng event sourcing, message broker, microservice hay hai database chỉ để sửa một query có side effect.

## 3. Ví dụ chính: xem trước voucher làm mất lượt sử dụng

Giả sử cửa hàng có mã giảm giá `WELCOME`: giảm một số tiền cố định trong giới hạn tổng giỏ hàng, hết hạn vào một thời điểm, và có số lượt sử dụng còn lại.

Yêu cầu sản phẩm:

- Màn hình giỏ hàng có thể **xem trước** ưu đãi bao nhiêu lần cũng được, không tiêu thụ voucher.
- Khi khách **xác nhận đơn**, hệ thống thử áp dụng và **ghi nhận** việc sử dụng voucher.
- Hai đơn cùng muốn dùng lượt cuối phải tuân thủ điều kiện về tồn kho voucher và không được tiêu thụ quá số lượt hợp lệ.
- Retry cùng một yêu cầu xác nhận đơn không được tiêu thụ voucher thêm lần nữa.

### 3.1. Thiết kế có mùi: query ngầm ghi dữ liệu

~~~typescript
class CouponService {
  constructor(
    private readonly coupons: CouponRepository,
    private readonly events: EventPublisher
  ) {}

  async getDiscountVnd(
    code: string,
    customerId: string,
    cartTotalVnd: number
  ): Promise<number> {
    const coupon = await this.coupons.findByCode(code);
    if (!coupon || coupon.remainingUses <= 0) {
      return 0;
    }

    const discountVnd = Math.min(
      coupon.discountVnd,
      cartTotalVnd
    );

    // Tác động phụ khó đoán từ tên "get".
    await this.coupons.decrementRemainingUses(code);
    await this.events.publish({
      type: "CouponRedeemed",
      couponCode: code,
      customerId
    });

    return discountVnd;
  }
}
~~~

`CouponRepository`, `EventPublisher` và cấu trúc `coupon` là interface giả định. Đoạn minh họa cố tình thiếu điều kiện ngày hết hạn, xử lý transaction và bảo vệ đồng thời để làm rõ vấn đề thiết kế.

Một caller mới có thể dùng hàm như sau:

~~~typescript
async function renderCartPreview(
  coupons: CouponService,
  code: string,
  customerId: string,
  totalVnd: number
): Promise<number> {
  return coupons.getDiscountVnd(code, customerId, totalVnd);
}
~~~

Nếu màn hình được tải lại ba lần, hoặc thư viện UI gọi lại thao tác để làm mới dữ liệu, ba lần `getDiscountVnd` có thể khiến lượt voucher giảm ba lần và phát ba sự kiện. **Caller có lý do tin đây chỉ là truy vấn**, trong khi trạng thái đã bị thay đổi.

### 3.2. Hệ quả có thể xảy ra

| Hành động của người dùng/hạ tầng | Kỳ vọng từ query | Rủi ro khi query âm thầm ghi |
| --- | --- | --- |
| Tải lại trang giỏ hàng | Xem ưu đãi hiện tại | Mỗi lần xem tiêu thụ một lượt |
| Refresh tự động | Cập nhật giao diện | Polling liên tục làm thay đổi trạng thái |
| Retry sau timeout | Thử lấy lại kết quả | Có thể ghi trùng nếu request trước đã hoàn tất |
| Preview nhiều sản phẩm | So sánh báo giá | Phát nhiều event “đã sử dụng” không đúng sự thật |
| Monitoring kiểm tra API | Thăm dò trạng thái | Health check vô tình thay đổi dữ liệu |
| Cache/prefetch | Chuẩn bị thông tin cho UI | Prefetch cũng tạo tác động nghiệp vụ |

**Dấu hiệu smell không phải có hai dòng `await`**, mà là **một thao tác quan sát kết quả mang theo trách nhiệm ghi nhận thay đổi nghiệp vụ**. Trong review cần tìm hiểu vì sao code ban đầu đặt như vậy và caller nào đã phụ thuộc vào hành vi cũ.

## 4. Kiểm chứng từ hợp đồng, không từ tên hàm

Trước khi refactor, hãy ghi lại “lời hứa” của thao tác:

| Câu hỏi | `getDiscountVnd` hiện tại | Hợp đồng mong muốn |
| --- | --- | --- |
| Đầu vào | Mã, khách hàng, tổng giỏ hàng | Dữ liệu đủ để đánh giá preview |
| Đầu ra | Giá trị giảm giá | Kết quả ước tính và lý do không đủ điều kiện |
| Có ghi trạng thái nghiệp vụ? | Có: giảm lượt voucher | Không |
| Có phát event nghiệp vụ? | Có: `CouponRedeemed` | Không |
| Có thể gọi lại khi retry? | Không an toàn nếu không có idempotency | Query có thể gọi lại mà không tiêu thụ |
| Có bảo đảm áp dụng được lúc checkout? | Không bảo đảm | Không; checkout phải kiểm tra lại |
| Người sở hữu quy tắc | Trộn đánh giá và ghi nhận | Phân định đọc với lệnh ghi |

Một phép kiểm tra xem voucher “có vẻ còn dùng được” là thông tin tại **thời điểm đọc**, không phải lời hứa giữ chỗ. Việc tách query và command còn cần quy định **khi nào quyết định thực sự được chốt**, ở bước checkout hay lúc tạo đơn.

### 4.1. Đặt tên đúng là cần nhưng chưa đủ

Đổi `getDiscountVnd` thành `redeemCoupon` sẽ báo trước có tác động phụ, nhưng UI vẫn cần **một đường preview không ghi**. Ngược lại, đổi thành `previewCoupon` trong khi giữ lại `decrementRemainingUses` chỉ làm tên sai hơn.

Refactoring cần làm rõ **hai trách nhiệm khác nhau**, chứ không chỉ chỉnh chữ.

## 5. Thiết kế lại hợp đồng: tách reader và command

Một ứng viên thiết kế tối thiểu là:

- `CouponQueries.previewCoupon`: đọc dữ liệu và tính **ước lượng** ở thời điểm gọi.
- `CouponCommands.redeemCoupon`: thử ghi nhận một lượt sử dụng theo điều kiện nghiệp vụ, kiểm tra lại và cập nhật **nguyên tử** ở storage.
- `CouponRedemptionStore`: bảo vệ tính đồng thời, định danh lệnh, tính nhất quán và ghi outbox nếu có event.

### 5.1. Kiểu dữ liệu và reader hẹp

~~~typescript
type CouponRecord = Readonly<{
  code: string;
  discountVnd: number;
  remainingUses: number;
  expiresAtEpochMs: number;
}>;

interface CouponReader {
  findByCode(code: string): Promise<CouponRecord | null>;
}

type CouponPreview =
  | Readonly<{ eligible: true; discountVnd: number }>
  | Readonly<{
      eligible: false;
      discountVnd: 0;
      reason:
        | "NOT_FOUND"
        | "EXPIRED"
        | "EXHAUSTED"
        | "CART_NOT_ELIGIBLE";
    }>;
~~~

Dùng `CouponReader` giúp query không cần biết các phương thức cập nhật. `CouponRecord` được khai báo `Readonly` để ngăn caller TypeScript gán lại thuộc tính trực tiếp, nhưng đó là **bảo vệ ở compile time**, không phải bảo đảm một adapter không thể ghi database. Cần test hợp đồng của adapter khi muốn xác minh side effect.

### 5.2. Query đọc và tính kết quả xem trước

~~~typescript
class CouponQueries {
  constructor(private readonly reader: CouponReader) {}

  async previewCoupon(
    code: string,
    cartTotalVnd: number,
    nowEpochMs: number
  ): Promise<CouponPreview> {
    if (cartTotalVnd <= 0) {
      return {
        eligible: false,
        discountVnd: 0,
        reason: "CART_NOT_ELIGIBLE"
      };
    }

    const coupon = await this.reader.findByCode(code);
    if (!coupon) {
      return {
        eligible: false,
        discountVnd: 0,
        reason: "NOT_FOUND"
      };
    }

    if (nowEpochMs >= coupon.expiresAtEpochMs) {
      return {
        eligible: false,
        discountVnd: 0,
        reason: "EXPIRED"
      };
    }

    if (coupon.remainingUses <= 0) {
      return {
        eligible: false,
        discountVnd: 0,
        reason: "EXHAUSTED"
      };
    }

    return {
      eligible: true,
      discountVnd: Math.min(
        coupon.discountVnd,
        cartTotalVnd
      )
    };
  }
}
~~~

Để code ví dụ tập trung, ta giả định `cartTotalVnd`, `discountVnd` và `expiresAtEpochMs` đã được kiểm tra theo hợp đồng: số tiền nguyên VND không âm và thời điểm hợp lệ. Những kiểm tra về khách hàng, giới hạn theo sản phẩm, thị trường hoặc nhóm người dùng có thể được thêm trong **domain eligibility policy** khi nghiệp vụ đòi hỏi; không nên tự xem đây là toàn bộ quy tắc voucher thực tế.

Vì `nowEpochMs` được truyền vào, phép tính có thể được test ở các mốc hết hạn mà không phải đổi đồng hồ hệ thống. Đọc từ database vẫn có thể cho kết quả khác ở hai lần gọi nếu lượt sử dụng được một yêu cầu khác tiêu thụ giữa chừng. **Query không thay đổi trạng thái** khác với **query trả kết quả bất biến theo thời gian**.

### 5.3. Command ghi nhận với hợp đồng rõ

~~~typescript
type RedeemCouponCommand = Readonly<{
  couponCode: string;
  customerId: string;
  orderId: string;
  cartTotalVnd: number;
  requestedAtEpochMs: number;
}>;

type CouponRedemptionResult =
  | Readonly<{ accepted: true; discountVnd: number }>
  | Readonly<{
      accepted: false;
      reason: "NOT_ELIGIBLE" | "ORDER_CONFLICT";
    }>;

interface CouponRedemptionStore {
  redeemIfEligible(
    command: RedeemCouponCommand
  ): Promise<CouponRedemptionResult>;
}

class CouponCommands {
  constructor(private readonly store: CouponRedemptionStore) {}

  redeemCoupon(
    command: RedeemCouponCommand
  ): Promise<CouponRedemptionResult> {
    return this.store.redeemIfEligible(command);
  }
}
~~~

Đây là **hợp đồng**, không phải một triển khai transaction hoàn chỉnh. Phương thức `redeemIfEligible` phải kiểm tra điều kiện **ngay tại thời điểm ghi**, không dùng kết quả preview như bằng chứng chắc chắn. Trong phiên bản thật, có thể cần thông tin về đơn, customer eligibility, giao dịch và coupon usage quota mà ví dụ đã lược giản.

Tên `redeemCoupon` báo cho caller rằng lời gọi có thể thay đổi dữ liệu. Việc trả `accepted` và số tiền được áp dụng là hợp lý trong API command thực tế; không cần chạy một query thứ hai chỉ để lấy kết quả lệnh vừa thực thi.

## 6. Sơ đồ luồng sau khi tách

~~~mermaid
flowchart TB
    UI["Giỏ hàng<br/>xem trước voucher"] --> Q["CouponQueries.previewCoupon"]
    Q --> R["CouponReader<br/>chỉ đọc"]
    R --> DB[("Coupon data")]
    UI2["Xác nhận đơn"] --> C["CouponCommands.redeemCoupon"]
    C --> S["CouponRedemptionStore<br/>transaction & idempotency"]
    S --> DB
    S --> O[("Transactional outbox")]
    O --> P["Publisher"]
    P --> E["CouponRedeemed event"]
~~~

Sơ đồ dùng **outbox** làm một phương án khi ứng dụng phát event sau cập nhật database. Nếu không có nhu cầu event, không cần thêm outbox chỉ để áp dụng CQS. Nếu event cần độ tin cậy cao, không nên đơn giản ghi database xong rồi publish mạng bên ngoài và giả định hai việc luôn cùng thành công.

**Không dùng kết quả preview để trừ lượt voucher về sau.** Hai người dùng có thể cùng thấy voucher còn một lượt. Chỉ một lệnh đổi trạng thái có kiểm tra nguyên tử mới có quyền quyết định ai được áp dụng.

## 7. Cạm bẫy TOCTOU: kiểm tra rồi ghi không đủ an toàn

**TOCTOU (time-of-check to time-of-use)** xảy ra khi trạng thái đã thay đổi giữa lúc kiểm tra và lúc sử dụng kết quả kiểm tra.

Giả sử voucher chỉ còn một lượt:

~~~text
T0: Order A preview → còn 1 lượt, đủ điều kiện.
T1: Order B preview → còn 1 lượt, đủ điều kiện.
T2: Order A redeem → tiêu thụ lượt cuối.
T3: Order B redeem → phải bị từ chối hoặc xử lý theo chính sách hết lượt.
~~~

Nếu code chỉ kiểm tra `remainingUses > 0` ở query trước đó rồi sau này giảm lượt không có kiểm tra nguyên tử, cả hai lệnh có thể tưởng mình hợp lệ.

### 7.1. Lệnh phải kiểm tra lại bên trong ranh giới ghi

Pseudo-code minh họa ý tưởng:

~~~text
redeemCoupon(orderId, couponCode, customerId, totalVnd):
  BEGIN TRANSACTION

  if exists committed redemption for this same command/order:
      return recorded result according to idempotency contract

  coupon = load coupon with suitable locking / concurrency control
  validate expiry, eligibility, order state, quota and amount

  if not eligible:
      record or return a defined rejection result
      finish transaction according to policy

  decrement coupon quota exactly once
  insert redemption with UNIQUE(orderId, couponCode)
  if event is required:
      write outbox event in the same transaction

  COMMIT
  return accepted result
~~~

Đây **không phải SQL chạy trực tiếp**. Trong triển khai thật, cách khóa, unique constraint, isolation level, xử lý deadlock, retry và idempotency phải được thiết kế theo database. Với storage phân tán, không thể mặc định mọi bước cùng transaction nếu đi qua nhiều hệ thống; cần orchestration, outbox hoặc cơ chế bù trừ phù hợp.

### 7.2. CQS không thay thế transaction

Tách query và command giúp hợp đồng rõ, nhưng **không tự tạo atomicity**. Command có thể vẫn gặp race nếu đọc-kiểm-tra-ghi qua nhiều thao tác không bảo vệ. Đừng dùng kết quả xanh của unit test thuần để kết luận mọi trường hợp đồng thời đã an toàn.

### 7.3. Idempotency không có nghĩa command không làm thay đổi trạng thái

Một command có thể được thiết kế sao cho retry cùng `orderId`/idempotency key trả cùng kết quả mà **không tiêu thụ lượt thêm**. Lần đầu nó vẫn là command ghi. Ngược lại, query đọc không đổi trạng thái nghiệp vụ cũng không bảo đảm kết quả bằng nhau giữa các lần đọc vì người khác có thể thay dữ liệu.

Phân biệt:

- **Read-only:** lời gọi không chủ ý tạo thay đổi nghiệp vụ.
- **Idempotent:** thực hiện lặp lại cùng hành động có cùng hiệu ứng cuối theo hợp đồng.
- **Atomic:** các điều kiện và thay đổi quan trọng diễn ra như một đơn vị nhất quán.
- **Deterministic:** cùng input và cùng trạng thái tham chiếu cho cùng kết quả.
- **Pure:** không có side effect phụ thuộc bên ngoài.

Năm tính chất liên quan nhưng không thể dùng thay nhau.

## 8. Mutable Data còn rò rỉ qua kết quả truy vấn

Một query không trực tiếp ghi database vẫn có thể trả về **tham chiếu tới dữ liệu mutable của đối tượng**. Caller sau đó sửa kết quả và vô tình sửa cả trạng thái gốc.

### 8.1. Ví dụ getter làm lộ mảng nội bộ

~~~typescript
type CartLine = {
  sku: string;
  quantity: number;
};

class CartBefore {
  constructor(private readonly lines: CartLine[]) {}

  getLines(): CartLine[] {
    return this.lines;
  }
}

const cart = new CartBefore([
  { sku: "P-01", quantity: 2 }
]);

const lines = cart.getLines();
lines[0].quantity = 999;
// Trạng thái nội bộ của cart cũng bị đổi theo tham chiếu.
~~~

Tên `getLines` gợi ý một phép đọc nhưng kết quả lại cho caller đường ghi vòng qua các operation nghiệp vụ. Nếu giỏ hàng yêu cầu số lượng dương, giới hạn tồn kho hoặc các bất biến khác, caller có thể bỏ qua toàn bộ.

### 8.2. Trả snapshot, sửa qua operation rõ nghĩa

~~~typescript
class Cart {
  private readonly lines: CartLine[];

  constructor(initialLines: ReadonlyArray<Readonly<CartLine>>) {
    this.lines = initialLines.map(line => ({ ...line }));
  }

  linesSnapshot(): ReadonlyArray<Readonly<CartLine>> {
    return this.lines.map(line => ({ ...line }));
  }

  changeQuantity(sku: string, newQuantity: number): void {
    if (!Number.isSafeInteger(newQuantity) || newQuantity <= 0) {
      throw new Error("Invalid quantity");
    }

    const line = this.lines.find(item => item.sku === sku);
    if (!line) {
      throw new Error("Item not found");
    }

    line.quantity = newQuantity;
  }
}
~~~

Ở ví dụ này, constructor sao chép input để caller không giữ tham chiếu đến mảng/line nội bộ; `linesSnapshot` trả bản sao nông đủ cho cấu trúc `CartLine` đơn giản chỉ chứa primitive. `ReadonlyArray<Readonly<CartLine>>` hỗ trợ kiểm tra kiểu cho caller TypeScript.

Nếu line có dữ liệu lồng nhau như `options: { ... }`, sao chép nông **không bảo vệ hết alias**. Cần thiết kế immutable record, sao chép sâu có kiểm soát, hoặc trả các DTO chỉ đọc phù hợp. Không mặc định `Readonly` hay `Object.freeze` ở một cấp sẽ bảo vệ toàn bộ object graph.

### 8.3. Mất dấu mutation khi trả object tham chiếu

Một getter `getSettings()` trả thẳng object global mutable cũng có vấn đề tương tự. Những nơi chỉ định đọc có thể chỉnh sâu một trường rồi làm thay đổi hành vi của những request khác. **Tách query và command** không chỉ là phân chia phương thức truy cập database; nó còn là quản lý **quyền thay đổi dữ liệu qua tham chiếu**.

## 9. Command không nhất thiết phải là method trong entity

Có nhiều thiết kế hợp lệ:

| Phong cách | Query | Command |
| --- | --- | --- |
| OOP | `order.statusSnapshot()` | `order.markPaid(...)` |
| Hàm thuần + dữ liệu bất biến | `getOrderStatus(snapshot)` | `markOrderPaid(snapshot, command)` trả snapshot mới, sau đó application lưu |
| Application service | `CouponQueries.previewCoupon` | `CouponCommands.redeemCoupon` |
| HTTP API | `GET /orders/{id}` | `POST /orders/{id}/cancel` |
| CQRS với read model riêng | Query handler đọc projection | Command handler ghi aggregate và phát event |

Trong phong cách hàm thuần, một hàm `markOrderPaid` **trả về object mới** mà không đổi input. Nó vẫn biểu diễn một **quyết định thay đổi trạng thái nghiệp vụ** ở mức domain; việc ghi vào persistence có thể do application service thực hiện. Vì vậy “command” không đồng nghĩa mọi hàm tên command bắt buộc mutate một biến global ngay trong lời gọi.

Ví dụ transition thuần:

~~~typescript
type OrderSnapshot = Readonly<{
  id: string;
  status: "PENDING" | "PAID";
  paidAtIso: string | null;
}>;

function markOrderPaid(
  order: OrderSnapshot,
  paidAtIso: string
): OrderSnapshot {
  if (order.status !== "PENDING") {
    throw new Error("Order is not pending");
  }

  return {
    ...order,
    status: "PAID",
    paidAtIso
  };
}
~~~

Hàm không ghi database và không sửa `order` ban đầu. Application service vẫn phải quyết định **khi nào** lưu snapshot mới, kiểm soát concurrency và tránh phát event trùng. `paidAtIso` trong ví dụ được giả định đã qua kiểm tra định dạng/offset tại ranh giới.

Một lợi ích của cách tách trách nhiệm là test được **quy tắc chuyển trạng thái** độc lập với việc lưu trữ.

## 10. HTTP, retry và an toàn của thao tác đọc

Trong API web, phương thức **GET** được thiết kế theo ngữ nghĩa truy xuất và không nên tạo thay đổi nghiệp vụ theo ý định request. Proxy, browser và hệ thống giám sát có thể retry, cache hoặc prefetch các request đọc.

Thiết kế đáng nghi:

~~~http
GET /coupons/WELCOME/apply?orderId=O-123
~~~

Nếu endpoint làm giảm lượt voucher và phát event, việc “GET” che giấu tác động phụ. Cách tách hợp đồng có thể là:

~~~http
GET /coupons/WELCOME/preview?cartTotalVnd=200000
POST /orders/O-123/coupon-redemptions
~~~

Đây chỉ là ví dụ route; một thiết kế production còn cần authentication, authorization, CSRF protections khi phù hợp, input validation, quota và idempotency. Đừng giả định chỉ đổi GET sang POST sẽ tự ngăn retry hoặc race.

### 10.1. Không đánh đồng “safe” với “không có tác động kỹ thuật nào”

Một request GET có thể ghi access log, metric hoặc cập nhật cache nội bộ. Điểm quan trọng là caller **không dùng GET để chủ động tạo thay đổi nghiệp vụ**. Nếu lượt truy cập ảnh hưởng số lượt nhận voucher, tính phí hoặc quyền truy cập, cần xem lại thiết kế: hiệu ứng ấy đã trở thành nghiệp vụ.

### 10.2. Command vẫn có thể được gọi lại

POST không mặc định idempotent. Trong hệ thống có mạng không đáng tin, client có thể retry khi không nhận response và không biết command trước đã hoàn tất hay chưa. Hợp đồng command nên có idempotency key hoặc chiến lược chống lặp khi nghiệp vụ yêu cầu, chẳng hạn khóa duy nhất theo `orderId` và `couponCode`.

## 11. Khi query có cache, audit hoặc log

Không nên biến CQS thành quy tắc cứng “một query không được ghi bất kỳ byte nào”. Hãy đánh giá **tính quan sát được** và **mức ảnh hưởng nghiệp vụ**.

| Tác động trong query | Có thể chấp nhận? | Câu hỏi quan trọng |
| --- | --- | --- |
| Ghi debug log hoặc trace | Thường có thể | Có làm lộ dữ liệu nhạy cảm, tạo chi phí hoặc quyết định nghiệp vụ không? |
| Tăng metric kỹ thuật | Có thể | Metric có được dùng làm điều kiện quota/thanh toán không? |
| Làm ấm cache | Có thể | Cache có làm thay đổi kết quả hoặc tạo stale data ngoài hợp đồng không? |
| Lazy load quan hệ ORM | Có thể về mặt kỹ thuật | Có làm query phát sinh chi phí/lỗi bất ngờ cần tài liệu không? |
| Ghi audit đọc dữ liệu nhạy cảm | Có thể là nghĩa vụ bảo mật | Cần mô tả hợp đồng, tuân thủ và test riêng |
| Tiêu thụ voucher | **Không** đối với preview | Lượt sử dụng là trạng thái nghiệp vụ |
| Giảm tồn kho / đặt giữ hàng | **Không** đối với truy vấn xem tồn | Đây là command reserve |
| Phát event `OrderPaid` | **Không** đối với query trạng thái | Event khẳng định thay đổi đã xảy ra |
| Ghi “khách đã xác nhận” | **Không** đối với kiểm tra điều kiện | Đây là command xác nhận |

Nếu một query audit đọc dữ liệu và audit log là nghĩa vụ phải được ghi đúng, việc ghi log không nhất thiết làm mất ý nghĩa read API, nhưng vẫn cần **thiết kế độ tin cậy và quyền truy cập**. Các tác động “kỹ thuật phụ trợ” cũng không được bỏ qua chỉ vì được phép trong CQS thực dụng.

## 12. Cách nhận ra mutation bị giấu trong codebase

Bắt đầu từ một **luồng sử dụng và yêu cầu thay đổi**, không chỉ tìm các hàm bắt đầu bằng `get`.

Ví dụ ticket:

> “Khi khách mở giỏ hàng và thử nhiều mã, không được tiêu thụ lượt voucher. Chỉ sau khi xác nhận đơn hợp lệ mới ghi nhận mã sử dụng.”

Lần theo đường chạy:

1. UI khi render gọi endpoint nào?
2. Endpoint gọi application service hay repository nào?
3. Trong call graph có `save`, `update`, `delete`, `decrement`, `publish`, `reserve` hoặc ghi cache nghiệp vụ không?
4. Có lệnh gọi gián tiếp qua hook, observer, event listener hoặc ORM callback không?
5. Kết quả query có chứa tham chiếu mutable tới state dùng chung không?
6. Có trạng thái khác bị đổi trước khi query trả lỗi hoặc timeout không?
7. Các caller hiện tại có đang dựa vào side effect cũ không?

### 12.1. Phiếu ghi bằng chứng

| Trường | Mẫu với voucher |
| --- | --- |
| Điểm vào | Giỏ hàng hiển thị preview |
| Tên API hiện tại | `getDiscountVnd` |
| Kỳ vọng | Đọc và ước tính giảm giá |
| Hành vi quan sát | Giảm `remainingUses`, phát `CouponRedeemed` |
| Tác hại tiềm ẩn | Refresh/retry tiêu thụ lượt |
| Nguồn kiểm chứng | Caller UI, repository write, event, test, log |
| Phần trách nhiệm cần tách | Xem trước eligibility và redeem tại checkout |
| Bất biến cần bảo vệ | Quota không âm, một order không redeem hai lần |
| Phần chưa biết | Cách rollback, khách hàng đủ điều kiện, giá đã chốt |
| Refactoring ứng viên | Query service + command store atomic |
| Test trọng yếu | Preview không ghi, redeem idempotent, concurrency |

### 12.2. Tín hiệu từ lịch sử thay đổi

Các ticket “refresh UI làm mất voucher”, “tăng retry do mạng”, “sai quota khi checkout đồng thời” cùng chạm một hàm `getDiscountVnd` gợi ý trách nhiệm đọc/ghi đã bị trộn. Nhưng churn cao hoặc nhiều commit chưa chứng minh smell; phải xem **nguyên nhân thật** của các thay đổi.

## 13. Chọn kỹ thuật refactoring phù hợp

| Vấn đề đã được xác minh | Kỹ thuật ứng viên | Điều cần bảo vệ |
| --- | --- | --- |
| Query vừa đọc vừa ghi | **Separate Query from Modifier** | Giữ hợp đồng đọc, kiểm soát nơi thay đổi trạng thái |
| Một method làm nhiều bước không cùng lý do thay đổi | **Extract Function / Extract Class** | Không tách transaction sai cách |
| Caller tự sửa trường của object qua getter | **Encapsulate Field**, immutable snapshot, operation có tên | Bất biến và tương thích |
| Các nơi chép cùng quy tắc eligibility | Domain policy dùng chung nếu thật sự cùng ngữ nghĩa | Tránh sai khác preview/redeem |
| Read model cần tốc độ hoặc hình dạng khác | Query projection hoặc CQRS nếu có căn cứ | Eventual consistency và độ trễ đồng bộ |
| Command dùng kết quả check cũ làm căn cứ ghi | Atomic check-and-update, locking / unique constraint | Không vượt quota, idempotency |
| Lời gọi query có tác động hạ tầng | Làm rõ contract và tách telemetry/cache khi cần | Độ tin cậy, riêng tư, quan sát |
| Data Class phơi mảng mutable | Defensive copy hoặc immutable representation | Không làm lộ tham chiếu nội bộ |

**Separate Query from Modifier** là refactoring trực tiếp cho bài học. Những lựa chọn khác chỉ nên được thêm khi bằng chứng cho thấy chúng giải quyết nguyên nhân liên quan.

### 13.1. Không tự nâng cấp thành CQRS toàn hệ thống

Tách hàm đọc và ghi có thể chỉ cần hai method trong cùng service. Đưa thêm event bus, hai database, projection và eventual consistency có thể tạo độ phức tạp không cần thiết. Nếu hệ thống thực sự cần nhiều read model, ghi có tính giao dịch và tải đọc lớn, CQRS mới là lựa chọn để đánh giá ở mức kiến trúc.

## 14. Quy trình refactoring từng bước

### Bước 1 — Chụp hợp đồng cũ

Ghi input, output, side effect, lỗi và nơi gọi `getDiscountVnd`. Cần biết caller nào **muốn đọc** và caller nào **thực sự cần tiêu thụ**. Đừng đổi hàm cũ thành query read-only ngay nếu checkout đang dựa vào side effect của nó; như vậy có thể khiến đơn mới không trừ voucher.

### Bước 2 — Viết characterization tests

Test hành vi đang có cho hai đường: xem trước và xác nhận. Nếu hiện tại preview bị tiêu thụ voucher sai, ghi rõ đây là **bug cần sửa** theo acceptance criteria, không gọi toàn bộ thay đổi là refactoring bảo toàn hành vi.

### Bước 3 — Tách phép đánh giá

Đặt logic đủ điều kiện và tính discount vào hàm/domain policy có contract rõ. Query dùng policy để hiển thị ước tính; command phải áp dụng lại policy trong ranh giới ghi để không tin dữ liệu stale.

### Bước 4 — Tạo query không có quyền ghi nghiệp vụ

Giới hạn dependency của `CouponQueries` vào `CouponReader`. Trả DTO/immutable snapshot, không để caller mutate object repository trả ra. Nếu reader có cache hoặc log, mô tả contract và test theo rủi ro.

### Bước 5 — Tạo command có quyền ghi rõ ràng

`CouponCommands.redeemCoupon` nhận định danh đơn hoặc idempotency key. Ở storage/domain layer, kiểm tra eligibility và cập nhật quota trong transaction phù hợp, lưu redemption và outbox/event nếu cần.

### Bước 6 — Chuyển caller theo mục đích

- Màn hình giỏ và các luồng **preview** → query.
- Xác nhận đơn và xử lý nghiệp vụ **thực thi** → command.
- Báo cáo lịch sử → đọc trạng thái/snapshot đã ghi, không gọi lại command.
- Job xử lý lại → tuân thủ idempotency và version của contract.

### Bước 7 — Bảo vệ ranh giới API

Đổi một endpoint công khai có thể yêu cầu giữ tương thích với client cũ. Nếu `getDiscountVnd` đang bị dùng như lệnh ghi qua GET, cần kế hoạch thay đổi API, test consumer và giai đoạn deprecate; không tự âm thầm thay tác động phụ cho tất cả client.

### Bước 8 — Chạy test theo tầng và xem diff

Kiểm tra từ unit test, integration, contract và đường lỗi. Đọc diff để xác nhận không đổi công thức giảm giá, điều kiện hết hạn, loại tiền hoặc thời điểm ghi ngoài phạm vi yêu cầu. Tách riêng phần sửa lỗi nghiệp vụ khi có.

### Bước 9 — Đo kết quả qua hành vi

Một kết quả tốt phải chứng minh: **preview không tiêu thụ**, **command không tiêu thụ trùng**, **quota được bảo vệ khi đồng thời** và **caller dễ hiểu ý định hơn**. Việc giảm số dòng hay tăng số service không phải tiêu chí đủ.

## 15. Kiểm thử query: kết quả và không thay đổi trạng thái

### 15.1. Unit test preview với một reader giả

Ví dụ Jest cho `CouponQueries` ở trên:

~~~typescript
describe("CouponQueries.previewCoupon", () => {
  const coupon: CouponRecord = {
    code: "WELCOME",
    discountVnd: 25_000,
    remainingUses: 1,
    expiresAtEpochMs: 2_000_000_000_000
  };

  it("provides the same preview for the same snapshot", async () => {
    const reader: CouponReader = {
      findByCode: jest.fn().mockResolvedValue(coupon)
    };
    const queries = new CouponQueries(reader);

    const first = await queries.previewCoupon(
      "WELCOME",
      100_000,
      1_900_000_000_000
    );
    const second = await queries.previewCoupon(
      "WELCOME",
      100_000,
      1_900_000_000_000
    );

    expect(first).toEqual({
      eligible: true,
      discountVnd: 25_000
    });
    expect(second).toEqual(first);
    expect(reader.findByCode).toHaveBeenCalledTimes(2);
  });

  it("reports expiration at the boundary", async () => {
    const reader: CouponReader = {
      findByCode: jest.fn().mockResolvedValue(coupon)
    };
    const queries = new CouponQueries(reader);

    await expect(
      queries.previewCoupon(
        "WELCOME",
        100_000,
        coupon.expiresAtEpochMs
      )
    ).resolves.toEqual({
      eligible: false,
      discountVnd: 0,
      reason: "EXPIRED"
    });
  });
});
~~~

Test này bảo vệ **quy tắc đọc ở cấp class**, không chứng minh adapter thực tế là read-only: một implementation `findByCode` vẫn có thể viết dữ liệu ở hậu trường. Với database thật, cần test tích hợp chụp `remainingUses` và số redemption trước/sau preview để xác nhận **không có mutation nghiệp vụ**.

### 15.2. Test integration không tiêu thụ

Một kịch bản cần có:

~~~text
Given coupon WELCOME có remainingUses = 1
And chưa có redemption của order mới
When gọi preview WELCOME hai lần
Then hai response mô tả ưu đãi theo dữ liệu đọc
And remainingUses vẫn bằng 1
And không phát CouponRedeemed
And không có bản ghi redemption mới
~~~

Đây là đặc tả kiểm thử, không phải mã Jest độc lập. Nếu hệ thống phát trace/metric kỹ thuật, test nên kiểm tra **trạng thái nghiệp vụ**, không thất bại chỉ vì có log hợp lệ.

### 15.3. Kiểm tra tham chiếu mutable

Với `Cart` trong phần trước:

~~~typescript
describe("Cart snapshot", () => {
  it("does not expose mutable internal line objects", () => {
    const cart = new Cart([
      { sku: "P-01", quantity: 2 }
    ]);

    const snapshot = cart.linesSnapshot();
    const changedLocalCopy = snapshot.map(line => ({
      ...line,
      quantity: 999
    }));

    expect(changedLocalCopy[0].quantity).toBe(999);
    expect(cart.linesSnapshot()[0].quantity).toBe(2);
  });

  it("changes quantities only through the operation", () => {
    const cart = new Cart([
      { sku: "P-01", quantity: 2 }
    ]);

    cart.changeQuantity("P-01", 3);
    expect(cart.linesSnapshot()[0].quantity).toBe(3);
    expect(() => cart.changeQuantity("P-01", 0)).toThrow();
  });
});
~~~

Bộ test này xác nhận snapshot độc lập với một phép biến đổi qua bản sao. Để kiểm tra sâu hơn việc caller cố ý thay đổi object trả về ở runtime, cần thiết kế test theo mức đảm bảo đã cam kết; không dùng `Readonly` như bằng chứng runtime bất biến hoàn toàn.

## 16. Kiểm thử command: ghi đúng một lần và xử lý lỗi

Test unit cho command handler thường xác nhận việc gọi đúng dependency; test giao dịch và cạnh tranh phải diễn ra ở tầng thực có thể cung cấp atomicity.

### 16.1. Kiểm tra contract command

~~~typescript
describe("CouponCommands.redeemCoupon", () => {
  it("delegates a redemption request to the write boundary", async () => {
    const store: CouponRedemptionStore = {
      redeemIfEligible: jest.fn().mockResolvedValue({
        accepted: true,
        discountVnd: 25_000
      })
    };
    const commands = new CouponCommands(store);

    const request: RedeemCouponCommand = {
      couponCode: "WELCOME",
      customerId: "customer-1",
      orderId: "order-1",
      cartTotalVnd: 100_000,
      requestedAtEpochMs: 1_900_000_000_000
    };

    await expect(commands.redeemCoupon(request))
      .resolves.toEqual({
        accepted: true,
        discountVnd: 25_000
      });

    expect(store.redeemIfEligible)
      .toHaveBeenCalledWith(request);
  });
});
~~~

Đây mới là test wiring của handler mỏng. Nó **không chứng minh** store bảo vệ quota. Không được lấy test spy/mock này làm thay thế test thực hiện lệnh với database.

### 16.2. Ma trận test quan trọng của write boundary

| Tình huống | Kết quả mong muốn trong ví dụ | Loại test |
| --- | --- | --- |
| Voucher còn lượt, đơn hợp lệ | Redeem được một lần và ghi đúng discount | Integration/transaction |
| Hết hạn tại thời điểm ghi | Không tiêu thụ, trả lý do không đủ điều kiện | Boundary/domain |
| Hai order đồng thời tranh lượt cuối | Tối đa một order tiêu thụ lượt cuối | Concurrency/integration |
| Retry cùng `orderId` | Không giảm quota lần hai; trả kết quả theo idempotency contract | Integration |
| `orderId` được dùng lại với nội dung khác | Không âm thầm ghi hai lần; báo conflict hoặc theo contract | Integration |
| Lưu redemption thành công nhưng publish event lỗi | Trạng thái và event không lệch nhau theo outbox/giải pháp được chọn | Failure integration |
| Storage trả timeout sau commit | Retry an toàn nhờ key và dữ liệu đã ghi | Failure integration |
| Đơn bị hủy trong lúc redeem | Hợp đồng nhất quán theo transaction/orchestration | Workflow integration |

Đặc biệt, test đồng thời không nên chỉ sử dụng một fake in-memory không có concurrency thực. Một số fake vô tình chạy tuần tự, khiến race condition không bao giờ lộ ra. Cần test với cơ chế persistence và isolation tương ứng sản phẩm.

## 17. Dữ liệu lịch sử, schema và consumer nhiều phiên bản

Giả sử hệ thống cũ đã phát event `CouponRedeemed` ngay khi khách preview. Sau khi sửa, event chỉ được phát tại checkout. Đó là **sửa hành vi nghiệp vụ**, dù tên class và chữ ký có thể chỉ đổi ít dòng.

Các consumer phải được kiểm tra:

- Analytics có đang coi mỗi `CouponRedeemed` là lượt dùng thật hay lượt xem?
- Báo cáo cũ có trộn dữ liệu sự kiện sai từ phiên bản trước không?
- Có hệ thống trừ quota dựa trên event thay vì trong transaction không?
- API/SDK cũ có caller dùng `getDiscountVnd` với ý định **tiêu thụ** không?
- Dữ liệu cũ có cần migration/reconciliation để sửa quota đã bị giảm sai không?

Nếu dữ liệu lịch sử đã bị ghi sai nghĩa, **refactoring không tự sửa lại dữ liệu quá khứ**. Có thể cần quy trình điều chỉnh riêng có kiểm toán và tiêu chí rõ. Không tự thay đổi một event cũ và tuyên bố mọi báo cáo sẽ đúng.

### 17.1. Hợp đồng tương thích

Khi tách API:

- Giai đoạn mới có thể cung cấp `previewCoupon` và `redeemCoupon` rõ nghĩa.
- Caller cũ được phân nhóm: caller cần đọc chuyển sang query; caller cần ghi chuyển sang command.
- Nếu API cũ được public và có cam kết hỗ trợ, có thể cần wrapper/versioning có thời hạn.
- Không đặt wrapper tên `getDiscountVnd` tiếp tục tiêu thụ mà không ghi chú rõ; đó là nguồn nhầm lẫn cần được xử lý theo kế hoạch deprecation.
- Đánh dấu khi nào có thể loại bỏ tên/hành vi cũ dựa trên consumer đã chuyển đổi.

Một wrapper tương thích chỉ là giải pháp **quản lý vòng đời hợp đồng**, không thay thế việc sửa ngữ nghĩa sai.

## 18. Liên hệ với các code smell trong module

| Code smell | Quan hệ với query trộn mutation | Điều cần kiểm chứng |
| --- | --- | --- |
| **Long Method** | Một hàm vừa đọc dữ liệu, tính giảm, ghi nhận, phát event và format response | Các bước có trách nhiệm khác nhau không, hay một command hợp lệ điều phối chúng? |
| **Large Class** | `CouponService` đồng thời xử lý preview, policy, quota, audit và tích hợp | Có nhiều lý do thay đổi độc lập không? |
| **Duplicate Code** | Preview và command cùng lặp lại điều kiện eligibility | Có **một** policy chung để dùng nhất quán mà không bỏ kiểm tra lúc ghi không? |
| **Feature Envy** | Service đọc sâu thuộc tính `coupon.remainingUses`, `coupon.policy` và sửa tùy tiện | Quy tắc thuộc coupon aggregate, policy hay transaction store? |
| **Shotgun Surgery** | Đổi quy tắc quota buộc sửa UI, API, service và job vì logic ghi rải rác | Điều kiện nghiệp vụ có được tập trung vào write boundary không? |
| **Mutable Data** | Caller có thể ghi trạng thái qua query hoặc tham chiếu trả về | Làm rõ quyền đọc/ghi và bất biến |

### 18.1. “Tách” không nhất thiết làm hết Long Method

Một command `placeOrder` có thể điều phối nhiều bước theo một use case duy nhất. Nó không phải query và có side effect là bình thường. Đừng tách mọi thao tác ghi thành các service độc lập nếu điều đó làm mất ranh giới transaction hoặc tính nhất quán.

### 18.2. Chia sẻ chính sách nhưng không chia sẻ thời điểm quyết định

Eligibility có thể được biểu diễn bằng một domain policy dùng chung giữa preview và redeem. Nhưng preview đọc **snapshot** để ước lượng, command chạy policy **trong ranh giới ghi** với trạng thái mới nhất. Tách hai đường không có nghĩa phải sao chép toàn bộ luật; chia sẻ luật không có nghĩa chấp nhận kết quả query cũ làm lệnh ghi.

### 18.3. Đừng biến query thành god query

Một lớp `GetEverythingService` trả mọi dữ liệu của đơn, khách, kho, tỷ giá và voucher chỉ để tránh nhiều lời gọi có thể tạo **Large Class/coupling** mới. Đặt query theo nhu cầu của use case và contract dữ liệu, không theo mục tiêu “mọi thứ chỉ có một điểm đọc”.

## 19. Các tín hiệu và chỉ số để ưu tiên điều tra

Không có ngưỡng “một câu lệnh write trong getter là luôn sai” nếu đó là cache/telemetry có chủ đích. Hãy xem các tín hiệu sau trong ngữ cảnh:

| Tín hiệu | Điều gợi ý | Giới hạn |
| --- | --- | --- |
| Query có lệnh ghi bảng nghiệp vụ | Tác động phụ ẩn có thể nguy hiểm | Cần biết write này là gì và contract ra sao |
| API GET phát event trạng thái | Có thể vi phạm kỳ vọng safe read | Event có thể chỉ là telemetry/audit; phải đọc ngữ nghĩa |
| Dữ liệu trả về bị thay đổi sau khi caller chỉnh | Rò rỉ tham chiếu mutable | Có thể là intentional mutable API, cần contract rõ |
| Test query cần dựng nhiều write dependency | Đọc/ghi bị trộn trách nhiệm | Some adapters có logging/cache hợp lệ |
| Tỷ lệ bug khi retry/refresh | Thao tác đọc có thể không an toàn khi gọi lại | Cũng có thể do transaction/idempotency riêng |
| Churn của một method | Nhiều yêu cầu đọc/ghi cùng sửa một nơi | Churn không tự chứng minh smell |
| Change coupling giữa UI/read/write | Quy tắc cùng bị sửa phân tán | Có thể là cập nhật hợp đồng hợp lệ |
| Tần suất event trùng hoặc quota âm | Bất biến chưa được bảo vệ | Có thể do concurrency, cần tìm nguyên nhân gốc |

Ưu tiên dựa trên **tần suất gọi query, mức nhạy cảm của state, tác động lỗi, chi phí sửa và khó khăn kiểm thử**, không chỉ tên phương thức.

## 20. Những sai lầm thường gặp

### Sai lầm 1 — Chỉ đổi tên `get` thành `process`

Tên mới có thể bớt gây hiểu lầm nhưng không tạo một đường truy vấn read-only cho những nơi cần xem trước. Cần tách trách nhiệm thật.

### Sai lầm 2 — Coi mọi log hoặc cache write là vi phạm CQS nghiêm trọng

Phải phân biệt side effect nghiệp vụ với hạ tầng phụ trợ. Dù cho phép ghi log, vẫn cần xem chi phí, riêng tư và độ tin cậy.

### Sai lầm 3 — Xem preview là quyền giữ chỗ

Một query trả “đủ điều kiện” không bảo đảm quyền áp dụng khi checkout. Command phải kiểm tra lại dưới cơ chế đồng thời phù hợp.

### Sai lầm 4 — Tách hai hàm nhưng lệnh ghi vẫn không nguyên tử

CQS cải thiện hợp đồng, không tự giải quyết TOCTOU, race hoặc double spending. Đặt điều kiện và thao tác ghi trong ranh giới có khả năng bảo vệ bất biến.

### Sai lầm 5 — Trả nguyên đối tượng mutable từ query

Ngay cả khi method query không gọi setter, caller có thể sửa tham chiếu trả về. Cân nhắc snapshot, immutable record, clone phù hợp hoặc read-only view.

### Sai lầm 6 — Đưa mọi thay đổi trạng thái vào getter để “tự đồng bộ”

Một getter `getBalance` tự trừ phí hoặc đặt lại trạng thái làm người gọi khó dự đoán hành vi. Hãy tách `calculatePendingFee`, `chargeFee` hoặc operation tương ứng theo nghiệp vụ.

### Sai lầm 7 — Biến CQS thành yêu cầu phải có hai database

Tách phương thức đọc/ghi không đòi CQRS toàn hệ thống. Kiến trúc phức tạp hơn phải có bằng chứng về tải, mô hình và chi phí.

### Sai lầm 8 — Cấm command trả bất kỳ kết quả nào

Lệnh tạo đơn có thể cần trả `orderId`, transaction reference hoặc kết quả accepted/rejected. Điều quan trọng là nó được công khai là **lệnh**, không bị nhầm với query.

### Sai lầm 9 — Test với fake tuần tự rồi kết luận đã chống race

Fake in-memory không kiểm chứng transaction isolation thực. Cần test integration với storage và cơ chế unique/idempotency tương ứng.

### Sai lầm 10 — Trộn sửa bug tiêu thụ voucher với thay chính sách giảm giá

Nếu bước refactor vừa tách query/command, vừa đổi ngưỡng giảm hay giới hạn theo khách hàng, test thất bại khó giải thích. Chia các thay đổi có mục tiêu rõ khi có thể.

### Sai lầm 11 — Quên consumer cũ đang dựa vào side effect

Một API tên `getDiscountVnd` có thể đã bị dùng sai như lệnh redeem bởi một client cũ. Cần kiểm kê và kế hoạch chuyển đổi, không chỉ đổi implementation rồi đợi client tự hiểu.

### Sai lầm 12 — Giữ một “write service” biết mọi chi tiết domain

Tách đọc và ghi mà dồn thanh toán, kho, coupon, email, báo cáo vào một class `CommandManager` có thể tạo Large Class. Chia theo trách nhiệm/use case, không chỉ theo nhãn đọc–ghi.

## 21. Bài tập tình huống

### Bài A — Cái tên nói “get” nhưng hành vi là “redeem”

`getCouponDiscount` trả số tiền giảm rồi giảm một lượt voucher. UI gọi khi render giỏ hàng.

**Gợi ý:** Đây là query có mutation nghiệp vụ ẩn. Cần đường preview read-only và command redeem, kèm test xác nhận preview không trừ quota.

### Bài B — Preview thấy còn một lượt

Hai đơn A và B đều preview và nhận `eligible: true` khi quota còn một. Sau đó cả hai đồng thời checkout.

**Gợi ý:** Query không giữ lượt và không bảo đảm điều kiện tương lai. Command phải kiểm tra lại và cập nhật quota nguyên tử; chỉ tối đa một order có thể tiêu thụ lượt cuối theo hợp đồng.

### Bài C — GET chỉ làm ấm cache

`GET /products/123` đọc database, cập nhật cache và ghi metric. Không thay tồn kho, giá, lượt mua hoặc quyền người dùng.

**Gợi ý:** Không vội kết luận vi phạm CQS ở mức nghiệp vụ. Cần kiểm tra cache/metric không trở thành tác động nghiệp vụ ngoài hợp đồng, và test đọc dữ liệu đúng.

### Bài D — Getter trả reference

`cart.getLines()` trả mảng nội bộ mutable. Caller thay `lines[0].quantity`.

**Gợi ý:** Đây là đường ghi vượt qua operation kiểm tra bất biến. Trả snapshot/immutable view phù hợp và dùng `changeQuantity` có validation để ghi.

### Bài E — Command trả về biên nhận

`placeOrder(command)` ghi đơn và trả `orderId` cùng tổng tiền đã chốt. Có trái CQS đến mức phải bỏ kết quả không?

**Gợi ý:** Không nhất thiết. Trong API thực tế, command có thể trả xác nhận hoặc dữ liệu cần thiết cho caller. Điều quan trọng là phân biệt nó là thao tác thay đổi trạng thái.

### Bài F — Hai đường tính eligibility

Preview và redeem đều có điều kiện ngày hết hạn và quota. Một nơi dùng `now > expiry`, nơi kia dùng `now >= expiry`.

**Gợi ý:** Có rủi ro Duplicate Code về cùng rule. Cân nhắc một policy dùng chung, nhưng command vẫn phải đọc và kiểm tra lại trạng thái trong ranh giới ghi.

### Bài G — Không thay đổi trạng thái nhưng kết quả query khác

Hai lần gọi `previewCoupon` cách nhau vài giây cho kết quả khác vì một order khác vừa tiêu thụ lượt cuối. Query đầu tiên có vi phạm CQS không?

**Gợi ý:** Không, nếu bản thân query không ghi. CQS không bảo đảm dữ liệu nguồn không thay đổi giữa các lần đọc.

### Bài H — Test đơn vị xanh nhưng production trừ lượt trùng

Unit test `CouponCommands` mock `redeemIfEligible` trả accepted, trong production hai request cùng giảm quota.

**Gợi ý:** Test mock chỉ chứng minh wiring. Cần test transaction, unique constraint, idempotency, race và timeout trên storage thật hoặc cơ chế tương đương.

### Bài I — Thao tác xem số dư tự khấu trừ phí

`getWalletBalance` tự trừ phí duy trì mỗi khi được gọi. Khách mở màn hình nhiều lần và thấy số dư giảm.

**Gợi ý:** Cần tách truy vấn số dư khỏi command ghi nhận phí, làm rõ thời điểm/phạm vi phí được áp dụng, idempotency và lịch sử giao dịch. Không tự quyết định chính sách thu phí chỉ từ refactoring.

## 22. Checklist trước khi hoàn thành

- [ ] Tôi xác định rõ **use case** đang hỏi thông tin hay muốn thay đổi trạng thái.
- [ ] Tôi đã đọc **caller** và hợp đồng hiện hành, không dựa vào tiền tố tên hàm.
- [ ] Tôi tìm mọi mutation trực tiếp, gián tiếp qua repository/event và qua tham chiếu trả về.
- [ ] Query không chủ ý ghi trạng thái nghiệp vụ; các tác động phụ trợ được hiểu và kiểm soát.
- [ ] Command có tên, input, hậu điều kiện, lỗi và kết quả rõ nghĩa.
- [ ] Preview không được xem là quyết định cuối cùng trong môi trường có cạnh tranh đồng thời.
- [ ] Điều kiện và cập nhật của command được bảo vệ bởi transaction/concurrency control thích hợp.
- [ ] Retry có chiến lược idempotency khi nghiệp vụ yêu cầu.
- [ ] Trạng thái nội bộ không bị chỉnh vòng qua snapshot/read result.
- [ ] Tôi biết phần nào là pure calculation, read adapter, domain policy, command và orchestration.
- [ ] Tôi **không tự áp CQRS lớn** khi tách query/command cục bộ là đủ.
- [ ] Tôi có test unit query, integration xác nhận không write, command failure/concurrency và contract.
- [ ] Tôi phân biệt refactoring bảo toàn hành vi với sửa bug hoặc đổi quy tắc nghiệp vụ.
- [ ] Tôi xem API, event, báo cáo, dữ liệu lịch sử và consumer nhiều phiên bản.
- [ ] Sau refactoring, quyền sở hữu quy tắc và phạm vi ảnh hưởng của thay đổi đã rõ hơn.

## 23. Kết luận

**Tách truy vấn dữ liệu khỏi thao tác làm thay đổi trạng thái là cách làm rõ lời hứa của API và quyền thay đổi dữ liệu.** Truy vấn cho phép người dùng quan sát hoặc ước tính; lệnh thể hiện ý định tác động vào hệ thống và phải chịu trách nhiệm về bất biến, cạnh tranh, lỗi và tính idempotent.

Với voucher, `previewCoupon` không nên tiêu thụ lượt sử dụng; `redeemCoupon` phải đánh giá lại điều kiện và ghi nhận đúng một lần trong ranh giới có khả năng bảo vệ quota. Với object trong bộ nhớ, getter cũng không được vô tình trao quyền sửa trạng thái qua một tham chiếu mutable. Việc tách này không đòi một kiến trúc CQRS phức tạp: hãy bắt đầu từ **luồng sử dụng, bằng chứng tác động phụ, test và hợp đồng**, rồi chọn bước refactoring nhỏ nhất thực sự giải quyết rủi ro.
