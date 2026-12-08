# Nhận diện tên hàm che giấu tác dụng phụ hoặc kết quả thực tế

Tên hàm là một phần của giao diện mà người đọc sử dụng để dự đoán điều gì xảy ra khi gọi hàm. Khi thấy `calculateTotal()`, ta thường kỳ vọng nó tính ra một giá trị. Khi thấy `reserveInventory()`, ta dự đoán việc giữ hàng sẽ thay đổi trạng thái hệ thống. Nếu `calculateTotal()` âm thầm giữ hàng, trừ điểm tích lũy hoặc phát sự kiện, tên hàm đã che giấu một phần quan trọng của hành vi.

Trong chương **Tên gọi và ý định** của mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, mục tiêu không chỉ là đặt tên ngắn gọn, dễ đọc. Người học cần nhận ra khi **tên, kết quả trả về và tác dụng phụ không cùng kể một câu chuyện**. Đây là một dấu hiệu thiết kế có thể làm caller dùng API sai, khiến test bỏ sót tình huống, gây lỗi khi thử lại thao tác hoặc làm việc refactoring khó an toàn hơn.

Tên gây hiểu lầm là **code smell cần kiểm chứng bằng ngữ cảnh**, không phải kết luận rằng hàm chắc chắn sai. Đôi khi API đã có hợp đồng rõ, tên theo quy ước của hệ thống hoặc hiệu ứng phụ chỉ là chi tiết nội bộ không quan trọng. Cần đọc cả implementation, caller, test và hợp đồng trước khi quyết định đổi tên, tách hàm hay chỉnh hành vi.

## 1. Tên hàm đang hứa hẹn điều gì?

Người gọi thường suy ra ít nhất bốn điều từ tên và chữ ký hàm:

| Khía cạnh | Câu hỏi của người gọi | Ví dụ về kỳ vọng |
| --- | --- | --- |
| **Ý định** | Hàm trả lời một câu hỏi hay thực hiện một hành động? | `isEligible()` có vẻ kiểm tra; `enroll()` có vẻ đăng ký. |
| **Kết quả** | Hàm trả về gì, với ý nghĩa nào? | `findUser()` có thể không tìm thấy; `calculateFee()` phải cho biết phí. |
| **Tác dụng phụ** | Gọi hàm có thay đổi trạng thái hoặc kích hoạt hệ thống khác? | `reserveSeat()` thay đổi tình trạng chỗ; `getSeatInfo()` thường chỉ đọc. |
| **Thất bại và thời gian** | Hàm có thể ném lỗi, trả trạng thái thất bại, chờ I/O hay chạy bất đồng bộ không? | `requireUser()` có thể ném lỗi nếu thiếu; hàm trả `Promise` cần được `await` khi thích hợp. |

Tên tốt giúp người dùng hình thành kỳ vọng **đủ đúng để sử dụng an toàn**. Nó không thể và cũng không cần chứa toàn bộ đặc tả. Ví dụ `loadCustomer()` có thể thực hiện truy vấn database hoặc dùng cache; tên đó không nhất thiết cam kết là một hàm thuần. Nhưng nếu nó còn tạo khách hàng mới khi không tìm thấy, tác động nghiệp vụ này cần được thể hiện rõ trong tên hoặc hợp đồng.

### Phân biệt ba loại “hiệu ứng”

Khái niệm *side effect* thường được dùng khá rộng, nên khi đánh giá cần nói rõ điều đang xét:

1. **Thay đổi trạng thái nghiệp vụ:** cập nhật đơn hàng, trừ tiền, tiêu thụ mã giảm giá, giữ tồn kho, thay đổi trường trên đối tượng mà caller đang nắm giữ. Đây là những hiệu ứng đặc biệt dễ gây bất ngờ nếu bị giấu dưới tên `get` hoặc `check`.
2. **Tương tác bên ngoài và hiệu ứng vận hành:** gọi mạng, ghi log, gửi thông báo, đẩy message, ghi metric. Một số thao tác có thể không đổi trạng thái nghiệp vụ nhưng vẫn có chi phí, lỗi, độ trễ hoặc dữ liệu quan sát được.
3. **Trạng thái triển khai nội bộ:** memoization, cache chỉ dùng trong nội bộ, bộ đếm tối ưu hóa. Không phải mọi thay đổi nội bộ đều cần nhét vào tên; chỉ cần làm rõ khi nó tác động đến hợp đồng như độ mới dữ liệu, thread safety, tài nguyên hoặc kết quả.

Một phép đọc từ database **không phải phép tính thuần** vì có I/O và có thể thất bại, nhưng cũng **không tương đương thao tác ghi**. Khi nói “hàm xem trước không có tác dụng phụ nghiệp vụ”, cần xác định cụ thể là không giữ hàng, không tạo giao dịch và không làm mất hiệu lực mã giảm giá.

## 2. Những kiểu lệch tên và hành vi thường gặp

| Tên/đoạn gọi dễ gây hiểu lầm | Hành vi thực tế bị che giấu | Vì sao nguy hiểm? | Cách cân nhắc |
| --- | --- | --- | --- |
| `getCustomer(id)` | Nếu thiếu thì tạo khách hàng mới | Một thao tác tra cứu có thể sinh dữ liệu và gửi sự kiện | Cân nhắc `findOrCreateCustomer()` hoặc tách `find` và `create`. |
| `isCouponValid(code)` | Đánh dấu coupon đã sử dụng | Caller chỉ muốn kiểm tra đã vô tình tiêu thụ coupon | Tách `checkCouponEligibility` khỏi `redeemCoupon`. |
| `calculateInvoiceTotal()` | Ghi hóa đơn, chốt số tiền và phát sự kiện | Gọi lặp để hiển thị có thể tạo nhiều bản ghi | Tách tính toán và phát hành, hoặc đặt tên hàm hành động. |
| `validateProfile(profile)` | Chuẩn hóa và sửa trực tiếp đối tượng đầu vào | Caller tưởng đối tượng còn nguyên sau kiểm tra | Tách `normalizeProfile` và `validateProfile`, hoặc công khai hành vi biến đổi. |
| `findOrders()` | Chỉ trả về đơn đầu tiên | Tên số nhiều làm caller nghĩ nhận một tập hợp | Đổi sang `findFirstOrder()` hoặc trả về danh sách. |
| `isPaymentSuccessful(id)` | Trả chuỗi `"pending"`, `"paid"` hoặc `"failed"` | Điều kiện `if (...)` có thể sai do chuỗi không rỗng luôn truthy | Đặt tên `getPaymentStatus()`, dùng kiểu trạng thái rõ ràng. |
| `deleteAccount(id)` | Chỉ chuyển tài khoản sang trạng thái tạm khóa | Người gọi tưởng dữ liệu đã bị xóa | Dùng `deactivateAccount()` hoặc `softDeleteAccount()` theo hợp đồng. |
| `getFreshPrice()` | Trả bản cache có thể cũ vài phút | Kết quả không thỏa kỳ vọng về độ mới | Đặt `getCachedPrice()` hoặc xác định rõ freshness policy. |

Các tên trong bảng chỉ là **dấu hiệu để đặt câu hỏi**. Một API `getOrCreate()` có thể hoàn toàn hợp lý nếu nghiệp vụ yêu cầu hành vi đó và tính đồng thời được xử lý đúng. Vấn đề xảy ra khi **caller không có cơ sở để biết một tác động quan trọng sẽ diễn ra**.

### Đọc tên theo động từ

- `get`, `find`, `list`, `read`, `preview`, `calculate`, `check`, `is` thường tạo kỳ vọng chủ yếu là quan sát/tính toán. Kiểm tra kỹ nếu implementation chứa `insert`, `update`, `delete`, `reserve`, `charge`, `publish` hoặc `send`.
- `create`, `save`, `update`, `reserve`, `redeem`, `charge`, `submit`, `send`, `archive` thường thể hiện hành động. Tên chưa đủ để biết chúng **trả về gì**, có idempotent không hoặc làm gì khi lỗi.
- `process`, `handle`, `do`, `execute`, `manage` quá chung nếu không cho thấy loại công việc. Trong bối cảnh handler/controller, `handle` vẫn có thể phù hợp; khi đó tên type, route, event và hợp đồng phải nói rõ chức năng.

Đừng dựa riêng vào tiền tố để kết tội. Ví dụ `getRemoteConfig()` có thể gọi mạng hợp lệ; vấn đề cần xem là **hành vi bên ngoài có nằm trong điều người gọi hiểu và chấp nhận không**.

## 3. Ca thực tế: “xem tổng tiền” lại giữ hàng và dùng mất coupon

Giả sử một ứng dụng thương mại điện tử có màn hình cho người mua **xem trước tổng tiền** trước khi đặt hàng. Quy tắc giả định là: tổng tiền các dòng hàng bằng `unitPriceVnd × quantity`; mã giảm giá trừ một số tiền bằng đồng, không làm tổng cuối âm. Khi xem trước, hệ thống **không được giữ hàng hoặc tiêu thụ mã giảm giá**.

Nhưng trong code TypeScript hiện có:

```ts
type CartItem = Readonly<{
  sku: string;
  unitPriceVnd: number;
  quantity: number;
}>;

type Cart = Readonly<{
  id: string;
  items: readonly CartItem[];
}>;

interface Inventory {
  reserve(cartId: string, items: readonly CartItem[]): Promise<void>;
}

interface Coupons {
  redeem(code: string, cartId: string): Promise<number>;
}

async function getCartTotalVnd(
  cart: Cart,
  couponCode: string | undefined,
  inventory: Inventory,
  coupons: Coupons
): Promise<number> {
  await inventory.reserve(cart.id, cart.items); // Ghi trạng thái tồn kho

  const subtotal = cart.items.reduce(
    (sum, item) => sum + item.unitPriceVnd * item.quantity,
    0
  );
  const discount = couponCode
    ? await coupons.redeem(couponCode, cart.id) // Tiêu thụ coupon
    : 0;

  return Math.max(0, subtotal - discount);
}
```

Tên `getCartTotalVnd` khiến caller dễ nghĩ đây là thao tác **đọc giá**. Trong thực tế, hàm đã:

1. Giữ hàng trong kho, có thể làm thay đổi khả năng đặt hàng của người khác.
2. Tiêu thụ coupon, có thể khiến lần gọi tiếp theo không được giảm giá.
3. Chỉ sau đó mới trả về một số tiền.

Tưởng tượng UI gọi hàm sau mỗi lần thay đổi số lượng hàng hoặc khi tải lại trang. Một hành động tưởng như vô hại có thể lặp lại việc giữ hàng hay làm coupon hết lượt. Ngoài ra, nếu `redeem` thất bại sau khi `reserve` đã thành công, hệ thống có thể còn giữ tồn kho dù không nhận được kết quả tổng tiền.

**Đây vừa là vấn đề đặt tên, vừa có thể là vấn đề ranh giới trách nhiệm và giao dịch.** Chỉ đổi tên thành `getAndReserveCartTotalVnd` giúp trung thực hơn, nhưng chưa đáp ứng nhu cầu sản phẩm về một thao tác xem trước không thay đổi trạng thái.

### 3.1. Khoanh vùng tác dụng phụ trước khi sửa

Một cách phân tích nhanh là lập bảng theo thứ tự lệnh:

| Bước | Đọc hay ghi? | Đối tượng tác động | Điều caller phải biết |
| --- | --- | --- | --- |
| `inventory.reserve(...)` | Ghi | Tồn kho / reservation | Có thể khóa tài nguyên; có nguy cơ lặp hoặc thất bại một phần. |
| `items.reduce(...)` | Tính toán | Dữ liệu đầu vào tại chỗ | Có thể bảo toàn hành vi khi trích xuất thành hàm thuần. |
| `coupons.redeem(...)` | Ghi | Trạng thái hoặc lượt sử dụng coupon | Không được gọi trong preview nếu hợp đồng yêu cầu chỉ xem. |
| `return Math.max(...)` | Trả kết quả | Người gọi | Giá trị cuối phụ thuộc vào hai thao tác ghi đã thực hiện. |

Điều cần kiểm chứng thêm: `reserve` và `redeem` có thực sự ghi hay chỉ mô phỏng? Chúng có idempotent không? Hệ thống có timeout, retry, transaction hoặc thao tác bù trừ không? Các câu trả lời phải dựa vào implementation, tài liệu hợp đồng và test, không suy đoán từ tên giao diện.

### 3.2. Thiết kế lại ranh giới: xem trước giá và xác nhận đơn

Một hướng tổ chức là tách **phép tính thuần**, **tra cứu điều kiện giảm giá** và **hành động xác nhận**. Dưới đây là phần lõi minh họa; logic xác nhận đơn thực tế còn cần giao dịch, tính nhất quán và chống gửi trùng.

```ts
function calculateSubtotalVnd(items: readonly CartItem[]): number {
  return items.reduce(
    (sum, item) => sum + item.unitPriceVnd * item.quantity,
    0
  );
}

// Chỉ trao quyền đọc cho bước xem trước.
interface CouponQuoteReader {
  previewDiscountVnd(code: string, cart: Cart): Promise<number>;
}

async function previewPayableTotalVnd(
  cart: Cart,
  couponCode: string | undefined,
  coupons: CouponQuoteReader
): Promise<number> {
  const subtotal = calculateSubtotalVnd(cart.items);
  const discount = couponCode
    ? await coupons.previewDiscountVnd(couponCode, cart)
    : 0;

  return Math.max(0, subtotal - discount);
}

interface InventoryReservation {
  reserve(cartId: string, items: readonly CartItem[]): Promise<void>;
}

interface CouponRedemption {
  redeem(code: string, cartId: string): Promise<void>;
}

// Đây là một phần của luồng đặt hàng, không phải hàm xem trước.
async function reserveInventoryAndRedeemCoupon(
  cart: Cart,
  couponCode: string | undefined,
  inventory: InventoryReservation,
  coupons: CouponRedemption
): Promise<void> {
  await inventory.reserve(cart.id, cart.items);
  if (couponCode) {
    await coupons.redeem(couponCode, cart.id);
  }
}
```

Các tên và kiểu tham số bây giờ truyền tải ý định rõ hơn:

- `calculateSubtotalVnd` chỉ sử dụng dữ liệu đầu vào để tính tiền hàng, không chạm vào I/O.
- `previewPayableTotalVnd` có thể đọc thông tin coupon từ hệ thống ngoài, nhưng **không được cấp khả năng giữ hàng hoặc tiêu thụ coupon**. Tên `preview` nhấn mạnh kết quả tạm tính và quyền sử dụng.
- `reserveInventoryAndRedeemCoupon` nói rõ hai thao tác ghi; nó không giả vờ là một hàm lấy giá.

Đây là ví dụ thiết kế ở mức API. **Không nên sao chép nguyên luồng ghi hai bước vào production rồi coi nó an toàn.** Nếu giữ hàng thành công nhưng redeem thất bại, cần xử lý nhất quán bằng transaction phù hợp, idempotency key, outbox/saga hoặc bù trừ tùy kiến trúc. Trước khi chốt đơn, hệ thống cần **kiểm tra lại giá, hiệu lực coupon và tồn kho** vì dữ liệu tại thời điểm preview có thể đã đổi.

### 3.3. Test phải phát hiện sự lệch giữa tên và hành vi

Test về kết quả số tiền là cần thiết nhưng **không đủ**. Một test chỉ khẳng định `getCartTotalVnd(...)` trả 350.000đ có thể xanh dù hàm vẫn âm thầm giữ hàng và tiêu thụ coupon.

Với API đã tách, ta có thể kiểm tra cả kết quả và việc **không xảy ra thao tác ghi**:

```ts
import { expect, it, vi } from "vitest";

it("preview không giữ hàng và không tiêu thụ coupon", async () => {
  const cart: Cart = {
    id: "cart-42",
    items: [{ sku: "BOOK", unitPriceVnd: 200_000, quantity: 2 }],
  };

  const reserve = vi.fn();
  const redeem = vi.fn();
  const previewDiscountVnd = vi.fn().mockResolvedValue(50_000);

  const amount = await previewPayableTotalVnd(
    cart,
    "SAVE50",
    { previewDiscountVnd }
  );

  expect(amount).toBe(350_000);
  expect(previewDiscountVnd).toHaveBeenCalledWith("SAVE50", cart);
  expect(reserve).not.toHaveBeenCalled();
  expect(redeem).not.toHaveBeenCalled();
});
```

Ở mức unit test, hai spy `reserve` và `redeem` không được truyền vào `previewPayableTotalVnd`, qua đó minh họa **giới hạn quyền truy cập** bằng interface. Trong kiểm thử tích hợp, còn cần xác nhận **trạng thái tồn kho và coupon thực tế không đổi** sau khi gọi endpoint xem trước; chỉ kiểm tra spy bị cô lập chưa chứng minh toàn hệ thống không có đường ghi gián tiếp.

Các trường hợp bổ sung nên có: không dùng coupon, coupon không hợp lệ, dịch vụ đọc coupon lỗi, hàng có nhiều dòng, số tiền giảm lớn hơn subtotal, retry lệnh giữ hàng và xác nhận thất bại một phần. Việc chọn test phải đi từ hợp đồng nghiệp vụ thực tế.

## 4. Tên che giấu **kết quả** dù không ghi trạng thái

Một số hàm không có side effect đáng kể nhưng tên vẫn khiến caller hiểu sai **kiểu hoặc ý nghĩa kết quả**.

### 4.1. Tên Boolean nhưng kết quả là trạng thái nhiều giá trị

Ví dụ:

```ts
type PaymentStatus = "pending" | "paid" | "failed";

function isPaymentSuccessful(orderId: string): PaymentStatus {
  // Đọc trạng thái từ một nguồn có sẵn, ví dụ minh họa.
  return paymentStatuses[orderId];
}

if (isPaymentSuccessful("order-1")) {
  // Sai: "pending" và "failed" đều là chuỗi không rỗng, cũng truthy.
  releaseGoods();
}
```

Tên bắt đầu bằng `is` khiến người đọc kỳ vọng `boolean`, nhưng hàm trả `PaymentStatus`. Với JavaScript/TypeScript, các chuỗi không rỗng đều là *truthy* nếu bị dùng trực tiếp làm điều kiện. Khai báo kiểu giúp phát hiện một số lỗi khi có type checking và lint phù hợp, nhưng điều đó không thay thế tên chính xác.

Cách cải thiện:

```ts
function getPaymentStatus(orderId: string): PaymentStatus {
  return paymentStatuses[orderId];
}

function isPaymentSuccessful(orderId: string): boolean {
  return getPaymentStatus(orderId) === "paid";
}

if (isPaymentSuccessful("order-1")) {
  releaseGoods();
}
```

Hai tên giờ tương ứng với hai loại kết quả: **lấy trạng thái** và **trả lời đúng/sai**. Trong ví dụ thực tế, `releaseGoods` còn cần được bảo vệ bằng cơ chế idempotency và điều kiện giao dịch khi có callback thanh toán lặp.

### 4.2. “Find”, “get” và trường hợp không tìm thấy

Xét hàm:

```ts
function findCustomer(id: string): Customer {
  const customer = customers.find((c) => c.id === id);
  if (!customer) throw new Error("Customer not found");
  return customer;
}
```

Theo nhiều quy ước, `find` gợi ý kết quả có thể thiếu, còn hành vi ném lỗi có thể hợp hơn với `requireCustomer` hoặc `getCustomerOrThrow`. Tuy nhiên, đó **không phải quy tắc phổ quát**: một codebase có thể dùng `find` với ngoại lệ theo hợp đồng đã công bố. Vấn đề là người gọi có thể dự đoán chính xác từ **tên + kiểu + tài liệu + thông lệ địa phương** hay không.

Hai lựa chọn minh bạch:

```ts
function findCustomer(id: string): Customer | undefined {
  return customers.find((c) => c.id === id);
}

function requireCustomer(id: string): Customer {
  const customer = findCustomer(id);
  if (!customer) throw new Error("Customer not found");
  return customer;
}
```

Việc đổi từ “ném lỗi” sang “trả `undefined`” là **thay đổi hợp đồng** đối với caller. Nếu cần giữ tương thích, phải giữ hành vi cũ và chỉ đổi tên/giới thiệu API mới có kế hoạch chuyển đổi; không xem tất cả các chỉnh sửa này là refactoring thuần túy.

### 4.3. Tên số nhiều, đơn vị và phạm vi kết quả

Hàm `listOrders()` trả một đơn đầu tiên, `calculatePrice()` trả số tiền **USD** nhưng caller hiểu là **VND**, hoặc `getLatestReport()` thực tế trả bản cache hôm trước đều có thể gây lỗi dù tính toán bên trong nhất quán.

Đặt tên như `findFirstOrder()`, `calculateTotalVnd()`, `getCachedReport()` có thể giúp, nhưng đôi khi cần mạnh hơn: dùng **kiểu dữ liệu có đơn vị**, mô tả mức độ mới hoặc mô hình hóa trường hợp thiếu dữ liệu. Tên chỉ là một lớp bảo vệ; kiểu và test giữ vai trò kiểm chứng.

## 5. Tại sao tên gây hiểu lầm dễ lan thành code smell khác?

Việc đặt tên sai thường không đứng một mình. Nó có thể che một ranh giới trách nhiệm chưa hợp lý:

| Code smell liên quan | Mối quan hệ với tên gây hiểu lầm | Câu hỏi chẩn đoán |
| --- | --- | --- |
| **Long Method** | Một hàm `calculate` dài vừa tính toán vừa đọc/ghi nhiều nguồn, khó nhận ra các hiệu ứng. | Có thể trích xuất phép tính thuần và thao tác I/O với tên riêng không? |
| **Large Class** | Lớp “manager” ôm thao tác xem, sửa, gửi thông báo; các method có tên chung chung. | Trách nhiệm nào thực sự thuộc lớp này, trách nhiệm nào có thể chuyển đi? |
| **Duplicate Code** | Nhiều hàm `validate` lặp logic nhưng một số còn chuẩn hóa hoặc ghi trạng thái. | Chúng có cùng hợp đồng hay chỉ giống bề ngoài? |
| **Feature Envy** | `getFinalPrice` truy cập và chỉnh dữ liệu của nhiều đối tượng khác, dấu hiệu hành vi có thể đặt sai chỗ. | Ai sở hữu quy tắc và các bất biến mà hàm đang thay đổi? |
| **Shotgun Surgery** | Một thao tác chốt đơn gây tác dụng phụ rải nhiều lớp, đổi chính sách phải sửa nhiều nơi. | Có thể tập trung orchestration và công khai các ranh giới command không? |

Sự hiện diện của code smell **không tự động yêu cầu áp dụng Extract Method hay Move Method**. Trước hết cần xác định hợp đồng, dữ liệu và mức độ rủi ro. Mục tiêu của refactoring là cải thiện trách nhiệm và khả năng bảo trì **mà giữ hành vi đã cam kết**. Nếu thay đổi hành vi lỗi hoặc thay đổi quy tắc nghiệp vụ, cần phân biệt rõ *bug fix* hay *requirement change* để viết test phù hợp.

## 6. Cách kiểm tra liệu một tên có che tác dụng phụ

Khi bắt gặp tên đáng nghi, thực hiện một cuộc điều tra nhỏ, có chứng cứ:

**Bước 1 — Ghi kỳ vọng từ phía caller.** Chỉ nhìn vào tên, chữ ký và nơi gọi, viết ra câu ngắn: “Hàm này trả gì? Có thể sửa trạng thái nào? Trường hợp lỗi diễn ra ra sao?” Nếu hai người hiểu khác nhau, đó là tín hiệu cần làm rõ hợp đồng.

**Bước 2 — Lần theo implementation và các lệnh gọi gián tiếp.** Tìm các thao tác như `save`, `update`, `delete`, `reserve`, `redeem`, `charge`, `publish`, `send`, thay đổi object truyền vào, ghi trạng thái toàn cục, sử dụng đồng hồ/ngẫu nhiên hoặc gọi dịch vụ ngoài. Kiểm tra **cả phương thức con**: một helper tên `normalize` có thể che lệnh ghi database.

**Bước 3 — Liệt kê hiệu ứng quan sát được.** Phân biệt thay đổi trạng thái nghiệp vụ, tương tác ngoài và cache nội bộ; ghi rõ thứ tự thao tác, cách xử lý lỗi, mức độ có thể gọi lại. Một hàm lấy thông tin qua HTTP có I/O nhưng không mặc nhiên là một command.

**Bước 4 — Đọc caller và hợp đồng.** Tìm chỗ hàm được gọi nhiều lần để hiển thị, kiểm tra điều kiện, chạy trong retry, cron, callback hoặc transaction. Xác nhận điều gì caller đang dựa vào, bao gồm giá trị `null/undefined`, ngoại lệ, đơn vị tiền và trạng thái bất đồng bộ.

**Bước 5 — Thu thập bằng chứng qua test và số liệu.** Unit test xác minh kết quả và tương tác; integration test kiểm tra số bản ghi, reservation, event hoặc số lần charge. Log/trace và metric có thể giúp phát hiện lệnh gọi lặp hoặc tăng số bản ghi sau một màn hình “xem trước”.

**Bước 6 — Chọn thay đổi nhỏ nhất giải quyết hiểu lầm.** Có trường hợp chỉ cần đổi tên và mô tả hợp đồng. Có trường hợp phải tách query/command hoặc đổi kiểu trả về; khi ấy cần test, migration và phạm vi review rõ ràng.

### Cách đọc diff và test để phát hiện tác dụng phụ ẩn

Không nên kết luận chỉ dựa vào số dòng mã hay một ngưỡng static analysis. Hãy hỏi:

- Test chỉ khẳng định số tiền trả về, hay còn kiểm tra **database, hàng đợi, tồn kho và coupon** không đổi khi xem trước?
- Nếu cùng lời gọi được thực hiện **hai lần**, trạng thái sau lần hai có khác không? Sự khác biệt đó có được hợp đồng cho phép?
- Nếu lời gọi thất bại **giữa chừng**, những tác dụng phụ nào đã xảy ra và được khôi phục thế nào?
- Nếu caller bỏ qua `await` hoặc chỉ dùng kết quả boolean, liệu thao tác vẫn chạy hoặc trạng thái bị hiểu sai không?
- Người review có thể biết hành vi quan trọng bằng cách đọc **tên, kiểu và một đoạn code ở caller** mà không phải đào nhiều lớp không?

Đặc biệt, **bài test “không tạo tác dụng phụ” là một khẳng định nghiệp vụ**: cần ghi rõ trạng thái nào phải giữ nguyên. Đừng test quá chặt vào chi tiết triển khai không quan trọng như số lần gọi một helper thuần nội bộ.

## 7. Chọn hướng refactoring phù hợp

Không phải mọi tên thiếu chính xác đều nên giải quyết bằng một kỹ thuật duy nhất.

| Tình huống sau khi điều tra | Hướng cải thiện | Điều cần giữ/kiểm chứng |
| --- | --- | --- |
| Hành vi đang đúng, tên không đúng với kết quả hoặc tác động | **Rename Function/Method** và cập nhật mô tả API | Giữ nguyên kết quả, side effect, lỗi và tương thích của caller. |
| Một hàm vừa tính toán vừa ghi dữ liệu, caller cần hai mục đích riêng | **Extract Function**, tách query/command với quyền truy cập rõ | Các trường hợp nghiệp vụ và side effect đã cam kết vẫn đúng; xây test cho API mới. |
| Hàm trả giá trị quá chung như `string` hoặc `number` gây hiểu nhầm đơn vị/trạng thái | Làm rõ kiểu kết quả, enum/value object hoặc tên chứa đơn vị | Chuyển đổi hợp đồng có kiểm soát nếu kiểu public thay đổi. |
| Side effect thuộc trách nhiệm của đối tượng/service khác | Cân nhắc **Move Method**, gom orchestration về chủ sở hữu phù hợp | Bất biến, transaction, concurrency và chi phí gọi qua ranh giới. |
| Cùng kiểm tra được viết nhiều nơi, mỗi chỗ có hành vi phụ khác nhau | Phân tách phần logic thuần trước khi trích xuất phần chung | Không vô tình hợp nhất hai chính sách hoặc hai loại hiệu ứng khác nhau. |
| Một API công khai đã được nhiều client sử dụng với tên cũ | Thêm API mới rõ ràng, đánh dấu deprecated và chuyển dần caller | Đảm bảo tương thích, tài liệu chuyển đổi và khả năng rollback. |

### Đổi tên khi nào là đủ?

Nếu `updateLastSeenAt()` thực sự chỉ cập nhật thời điểm truy cập, việc đổi từ `checkActiveUser()` sang tên nêu rõ tác động có thể đủ **nếu caller vốn được phép cập nhật**. Cần xác nhận bằng test và chỉnh tất cả chỗ gọi.

Nếu yêu cầu là “chỉ kiểm tra người dùng có hoạt động hay không”, thì đổi tên một hàm có ghi trạng thái **không giải quyết được vấn đề**; cần thiết kế một đường đọc an toàn. Phân biệt “tên diễn tả sai hành vi đúng” với “hành vi không phù hợp nhu cầu” trước khi sửa.

### Command–Query Separation là hướng dẫn, không phải mệnh lệnh tuyệt đối

Một quy tắc thiết kế hữu ích là tách **query** (trả thông tin, không đổi trạng thái nghiệp vụ) khỏi **command** (thực hiện thay đổi). Điều này giúp dự đoán hiệu ứng và viết test.

Tuy nhiên, command **có thể trả kết quả hợp lệ**, như `reserveSeat()` trả `reservationId` hoặc `createOrder()` trả đơn mới. Cần đặt tên rõ về **hành động** và **ý nghĩa của kết quả**, thay vì ép mọi command thành `void`. Ngoài ra, Command–Query Separation ở mức phương thức **khác** với CQRS ở mức kiến trúc; không cần xây hai hệ thống đọc/ghi riêng chỉ để sửa một tên hàm.

## 8. Những tình huống biên cần phán đoán

**Getter có lazy loading hoặc cache.** `getSettings()` có thể khởi tạo cache lần đầu. Nếu chỉ là chi tiết nội bộ ổn định và không làm thay đổi hành vi nghiệp vụ, tên `getSettings` vẫn có thể phù hợp. Nếu cache khiến kết quả chậm cập nhật, phát sinh thread safety issue hoặc gọi mạng tốn kém, cần làm rõ chính sách và kiểm chứng.

**Hàm kiểm tra có ghi log.** `isEligible()` ghi log hoặc metric không nhất thiết là code smell đáng sửa; log phục vụ vận hành có thể được chấp nhận. Nhưng nếu nó gửi notification, ghi bản kiểm toán bắt buộc, hoặc làm thay đổi trạng thái xét duyệt, không được coi là phép kiểm tra vô hại.

**Hàm `validate` vừa chuẩn hóa vừa kiểm tra.** Nếu API có chủ đích trả về **bản chuẩn hóa mới**, tên `parseAndValidate` hay `normalizeAndValidate` và kiểu trả về rõ có thể đủ. Nếu nó sửa trực tiếp object đầu vào mà caller không biết, hãy cân nhắc hàm thuần trả bản mới hoặc công bố rõ mutating contract.

**Hàm có retry.** Một truy vấn đọc có thể retry thường khá an toàn, nhưng thao tác như `chargePayment()` hoặc `redeemCoupon()` cần idempotency và cơ chế nhận diện kết quả khi timeout. Tên nói đúng “charge” không tự động bảo đảm nghiệp vụ an toàn khi gọi lại.

**Tên theo framework.** Handler `handle(event)` có thể không mô tả được mọi hiệu ứng nếu tách khỏi context, nhưng trong lớp `PaymentCapturedHandler` hoặc một route đã đặt tên rõ, ngữ cảnh có thể đủ. Tránh đổi tên trái giao thức framework chỉ để bám một quy tắc đặt tên cứng nhắc.

**Thay hành vi trong lúc đổi tên.** Chuyển `getUser()` từ “tạo nếu không có” sang “trả `undefined`” là thay đổi hợp đồng, không chỉ là Rename Method. Hãy có test thể hiện khác biệt dự kiến và kế hoạch cập nhật caller.

## 9. Bài tập tình huống

### Tình huống A — “kiểm tra tồn kho”

```ts
async function isItemAvailable(sku: string): Promise<boolean> {
  const item = await inventory.findBySku(sku);
  if (!item || item.availableQuantity < 1) return false;

  await inventory.decreaseAvailable(sku, 1);
  return true;
}
```

**Câu hỏi:** Tên gợi ý gì? Hàm thực hiện thêm tác dụng phụ nào? Hai caller cùng kiểm tra trước khi hiển thị nút “Mua” có thể gây ra chuyện gì? Nếu nghiệp vụ cần vừa kiểm tra vừa giữ một sản phẩm, nên đặt tên và ranh giới API thế nào?

**Gợi ý:** `isItemAvailable` gợi ý một phép hỏi trả `boolean`. Thực tế hàm còn giảm `availableQuantity`, có thể làm hết hàng chỉ qua thao tác xem hoặc kiểm tra lặp. Với đường đọc, dùng `checkAvailability` hoặc `getAvailability` không ghi trạng thái. Với thao tác đặt hàng, dùng `tryReserveItem` có hợp đồng rõ về kết quả và cơ chế giữ hàng nguyên tử; **không tách check rồi decrease thành hai thao tác thiếu đồng bộ trong môi trường đồng thời**.

### Tình huống B — “lưu hồ sơ”

```ts
async function saveProfile(profile: Profile): Promise<boolean> {
  await database.updateProfile(profile);
  await email.sendWelcomeMessage(profile.email);
  return true;
}
```

**Câu hỏi:** Tên `saveProfile` đã đủ mô tả chưa? Tác động nào dễ gây bất ngờ? Chỉ đổi tên thành `saveProfileAndSendWelcome` có giải quyết mọi vấn đề không?

**Gợi ý:** Gửi email chào mừng khi lưu hồ sơ có thể bất ngờ, đặc biệt khi cập nhật hồ sơ nhiều lần. Đổi tên làm rõ hơn nhưng cần xác minh chính sách chỉ gửi email khi tạo mới hay mỗi lần cập nhật; xử lý email thất bại sau khi database đã ghi; nguy cơ gửi trùng khi retry. Có thể tách hành vi và phát sự kiện theo quy tắc nghiệp vụ, sử dụng outbox/idempotency nếu phù hợp. Không tự ý bỏ email nếu nó thuộc hợp đồng hiện hành.

### Tình huống C — “kết quả thực tế”

```ts
function isActiveAccount(account: Account): string {
  return account.status; // "active" | "suspended" | "closed"
}
```

**Câu hỏi:** Vấn đề nào tồn tại ngay cả khi hàm không ghi dữ liệu?

**Gợi ý:** Tên `isActiveAccount` gợi ý boolean nhưng trả trạng thái chuỗi. Chọn `getAccountStatus` nếu cần enum trạng thái, hoặc trả `account.status === "active"` với kiểu `boolean` nếu cần phép hỏi. Test phải bao gồm `suspended` và `closed` để tránh lỗi truthiness.

## 10. Checklist review tên hàm và tác dụng phụ

Khi đọc một method hoặc PR liên quan đến đặt tên, kiểm tra lần lượt:

1. **Tên có thể hiện đúng ý định?** Người gọi đoán được đang quan sát, tính toán hay thực hiện một command?
2. **Giá trị trả về có phù hợp tên?** Boolean, tập hợp, một bản ghi, optional, trạng thái, đơn vị tiền hoặc thời điểm có rõ không?
3. **Có hiệu ứng phụ không được gợi ý?** Ghi database, giữ tồn kho, trừ tiền, gửi email/event, sửa input hay thay đổi global state?
4. **Có các hiệu ứng gián tiếp không?** Đã xem những helper/service được gọi bên trong và đường lỗi nửa chừng chưa?
5. **Caller có dựa vào giả định sai không?** Có nơi gọi để preview, gọi lại khi render/retry, bỏ qua kết quả hay dùng chuỗi như boolean?
6. **Test bảo vệ đúng hợp đồng chưa?** Có test cả giá trị trả về lẫn trạng thái bên ngoài, trường hợp biên, thất bại và retry?
7. **Hướng cải thiện có đúng phạm vi không?** Đổi tên, tách query/command, đổi kiểu hay sửa behavior cần được phân loại, test và review riêng.
8. **Đã xem ngữ cảnh và chi phí chưa?** Không tự động tách mọi getter hoặc đổi mọi tên theo một danh sách tiền tố; ưu tiên chỗ gây nhầm lẫn và rủi ro bảo trì thực tế.

**Điểm cần nhớ:** Một hàm có thể trả về kết quả đúng mà vẫn là nguồn lỗi vì **tên khiến người khác không thấy những gì nó thay đổi**. Ngược lại, một hàm không ghi gì cũng có thể nguy hiểm nếu tên hứa một loại kết quả nhưng trả loại khác. Nhận diện đúng chênh lệch giữa **tên, hợp đồng, kết quả và tác dụng phụ** là bước đầu để chọn refactoring nhỏ, có test, đúng trách nhiệm và tránh sửa máy móc.
