# Phân biệt quan hệ cộng tác cần thiết với phụ thuộc vào cách cài đặt

Một hệ thống đặt hàng có hai thành phần: **Checkout** quyết định người dùng đang đặt hàng gì, còn **Inventory** quản lý số lượng tồn và những lượt giữ hàng. Để xử lý nhanh, Checkout trực tiếp đọc **inventory.onHandQty**, trừ **inventory.reservedQty**, rồi thêm mã giữ hàng vào **inventory.reservations**. Hôm sau Inventory đổi từ một bộ đếm sang nhiều lô hàng theo kho. Bất ngờ, mọi đoạn checkout biết cấu trúc cũ đều phải sửa; nguy hiểm hơn, một caller có thể tự tăng **reservedQty** mà quên ghi reservation tương ứng.

Hai thành phần **cần cộng tác** để hoàn thành nghiệp vụ đặt hàng. Vấn đề không phải việc Checkout gọi Inventory; vấn đề là **Checkout biết và thao tác những chi tiết mà Inventory phải tự sở hữu**. Đây là dấu hiệu của **Inappropriate Intimacy (phụ thuộc quá sâu vào chi tiết nội bộ)**, thuộc chương **Phụ thuộc chi tiết nội bộ**.

Bài này thuộc học phần **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**: nhận diện các code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, rồi dùng ngữ cảnh, test và bằng chứng thay đổi để đánh giá rủi ro. Chúng ta sẽ phân biệt **cộng tác qua hợp đồng có ý nghĩa** với **phụ thuộc vào cách lưu trữ, thứ tự bước, cấu trúc dữ liệu hoặc thuật toán nội bộ**, từ đó chọn cách refactor thay vì chỉ xóa getter hoặc thêm interface theo máy móc.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **quan hệ cộng tác cần thiết** với **sự thân mật không phù hợp giữa các thành phần** về dữ liệu, trạng thái và cách cài đặt.
2. Nhận diện các tín hiệu: truy cập sâu chuỗi object, chỉnh collection thuộc đối tượng khác, gọi method theo thứ tự ngầm, phụ thuộc field/protected method, rò rỉ kiểu hạ tầng và sửa đồng thời nhiều lớp.
3. Đánh giá **ai sở hữu bất biến, ai được thay đổi state và thành phần nào nên chịu trách nhiệm cho từng quyết định**.
4. Refactor một ví dụ TypeScript từ Checkout tự sửa số liệu Inventory sang hợp đồng **reserve()** có kiểm soát.
5. Chọn giữa **Encapsulate Field/Collection**, **Move Method**, **Hide Delegate**, **Introduce Interface/Port**, tạo snapshot/DTO và **giữ nguyên cộng tác hợp lệ**.
6. Thiết kế unit test, contract test và integration test để bảo vệ hành vi, tính tương thích, idempotency và cập nhật đồng thời.
7. Đánh giá trade-off về coupling, cohesion, hiệu năng và độ rõ, tránh tạo lớp trung gian vô nghĩa hoặc giấu dữ liệu cần thiết.

## 2. Cộng tác là cần thiết; biết cấu trúc nội bộ không nhất thiết cần thiết

Một hệ thống có nhiều trách nhiệm **bắt buộc** có tương tác:

- Checkout phải **yêu cầu giữ hàng** trước khi xác nhận đơn.
- Order phải **cung cấp thông tin** phục vụ hóa đơn hoặc giao hàng.
- Một use case phải **gọi repository**, chính sách phân quyền và adapter bên ngoài.
- Một dịch vụ báo cáo phải **đọc projection** từ nhiều nguồn.

Đó là **collaboration**: thành phần A cần một khả năng hoặc dữ liệu được công bố có chủ đích từ B. Không thể kết luận chỉ từ việc **A gọi nhiều method của B** rằng quan hệ ấy là smell.

**Inappropriate Intimacy** đáng nghi khi A còn phụ thuộc vào **cách B thực hiện công việc**: field riêng, thứ tự set nhiều thuộc tính, loại collection, thuật toán nội bộ, chi tiết ORM hoặc một nhóm trạng thái mà chỉ B mới có thể bảo đảm đúng. Thay vì nói **“B hãy giữ cho tôi hai sản phẩm”**, A tự thực hiện từng bước giữ hàng thay B.

### 2.1. So sánh trực tiếp

| Cộng tác có chủ đích | Phụ thuộc vào cài đặt |
| --- | --- |
| **inventory.reserve(sku, qty, requestId)** | Đọc **onHand - reserved**, tự ghi **reserved += qty** |
| **order.ship(trackingNumber)** | Tự đặt **order.status = "shipped"**, rồi mới set tracking |
| **money.add(otherMoney)** | Lấy **money.cents** từ hai object, cộng và tự quyết định tiền tệ |
| **gateway.capture(request)** | Đọc state nội bộ SDK rồi tự chuyển mã lỗi ở mọi caller |
| Đọc **OrderSummaryDto** dành cho báo cáo | Duyệt trực tiếp entity ORM cùng collection lazy/proxy không có hợp đồng |
| Cộng tác theo **một giao thức ổn định** | Caller cần biết **Map, mảng, cache hoặc sequence nội bộ** |

**Không phải API càng ít getter càng tốt.** Một read model hoặc DTO dành cho hiển thị có thể công khai nhiều field vì đó là **hợp đồng dữ liệu** của nó. Vấn đề là caller có đang **ra quyết định hoặc ghi state mà chủ sở hữu cần bảo vệ** hay không.

### 2.2. Hai mức phụ thuộc cần phân biệt

**Phụ thuộc hợp đồng (contract coupling)** là điều kiện để các thành phần cộng tác: tham số, ý nghĩa hành vi, kết quả, lỗi có tên và mức nhất quán được cam kết.

**Phụ thuộc cấu trúc/triển khai (implementation coupling)** là khi caller buộc biết B dùng một **Map** hay **Array**, lưu tổng hay tính động, gọi phương thức **prepare()** trước **commit()**, hoặc truy vấn qua bao nhiêu bảng. Cách cài đặt của B đổi thì A phải đổi dù yêu cầu đối với A không đổi.

Một API tốt không loại bỏ mọi phụ thuộc; nó **giữ lại phụ thuộc có ý nghĩa và giấu những chi tiết có thể thay đổi độc lập**.

## 3. Những tín hiệu của Inappropriate Intimacy

### 3.1. Caller đọc và sửa trạng thái mà một đối tượng khác phải bảo vệ

~~~ts
// Minh họa một hành vi dễ phá bất biến, không phải code khuyến nghị.
stock.reservedQty += quantity;
stock.reservations.set(reservationId, quantity);
~~~

Nếu một dòng lỗi giữa hai lệnh, hoặc một caller chỉ thực hiện một lệnh, **hai biểu diễn của cùng một thông tin không còn nhất quán**. Quy tắc “reservedQty bằng tổng quantity của các reservation đang hoạt động” thuộc chủ sở hữu Inventory, không nên phụ thuộc vào việc mọi caller đều nhớ làm đúng hai bước.

### 3.2. Truy cập qua nhiều đối tượng để quyết định ở tầng cao hơn

~~~ts
// Ví dụ giả định về việc phụ thuộc vào cấu trúc dữ liệu bên trong.
const city = order.customer.profile.address.city;
~~~

Chuỗi truy cập dài có thể báo hiệu caller phải biết **Order giữ Customer, Customer giữ Profile, Profile giữ Address**. Nếu chỉ muốn xuất DTO địa chỉ, truy cập này có thể chấp nhận trong mapper được phép biết schema. Nếu caller dùng chuỗi ấy để quyết định giao hàng và mỗi lần mô hình đổi đều phải sửa, cân nhắc một contract như **order.deliveryDestination()** hoặc **shippingAddress** có ý nghĩa miền.

Không nên áp quy tắc “chỉ được gọi một dấu chấm”: **chuỗi truy cập dữ liệu thuần, bất biến và có hợp đồng** không tự động là smell.

### 3.3. Nhiều lời gọi có thứ tự bắt buộc nhưng không được mô tả

~~~ts
// Caller phải tự biết thứ tự nguy hiểm:
// payment.setAmount(amount);
// payment.setCurrency("VND");
// payment.markCaptured();
~~~

Nếu trạng thái chỉ hợp lệ sau **cả ba thao tác**, một API **recordCapture(amount, currency)** hoặc value object **Money** có thể bảo vệ tốt hơn. Thứ tự gọi có thể là một phần hợp lệ của giao thức nhiều bước, nhưng phải có **state machine/hợp đồng rõ** thay vì quy ước ẩn.

### 3.4. Một thay đổi nội bộ kéo theo sửa nhiều consumer

Inventory chuyển từ **reservedQty** sang danh sách reservation theo từng kho. Nếu Checkout, màn hình quản trị, worker và báo cáo đều tự tính bằng field cũ, các file phải sửa dù hành vi **“giữ đủ số lượng”** không đổi. Đây có thể là **Shotgun Surgery** do phụ thuộc triển khai.

Tuy vậy, nếu sản phẩm **thật sự thay đổi hợp đồng** từ một kho sang nhiều kho, các consumer có thể cần cập nhật chính đáng. **Số file cùng sửa chỉ là tín hiệu, không phải bằng chứng tự thân**.

### 3.5. Sử dụng private/protected, reflection hoặc subclass để đi vòng

Sử dụng kỹ thuật **friend**, **reflection**, ép kiểu để gọi field nội bộ, kế thừa chỉ nhằm chạm vào **protected state**, hoặc phụ thuộc một lớp framework chưa cam kết API đều có thể tạo ràng buộc khó thay đổi. Một extension point **protected** được framework công bố có thể hợp lệ; hãy kiểm tra **hợp đồng ổn định và mục đích chính thức** trước khi kết luận.

### 3.6. Rò rỉ chi tiết kỹ thuật qua ranh giới miền

Use case nhận trực tiếp **Mongo cursor**, **ORM session**, cấu trúc lỗi của SDK hoặc cache key, rồi tự giải quyết nghiệp vụ. Khi hạ tầng thay đổi, logic ứng dụng phải sửa. Một mapper/adapter có thể chuyển các chi tiết này thành **hợp đồng có ý nghĩa ở tầng tương ứng**.

## 4. Những câu hỏi kiểm chứng trước khi gọi đó là code smell

| Câu hỏi | Bằng chứng cần tìm |
| --- | --- |
| A thực sự cần B làm gì? | Một hành động hoặc kết quả có thể mô tả bằng ngôn ngữ miền |
| Dữ liệu nào do B sở hữu? | Field, collection, invariants, lifecycle và quyền ghi |
| B có thể đổi cài đặt mà vẫn giữ cùng hợp đồng không? | Thử chuyển Map sang database hoặc thay phép lưu trữ |
| A có buộc biết thứ tự bước nội bộ của B không? | Call sequence, tài liệu, test theo trạng thái |
| Phần phụ thuộc có thuộc **API công khai ổn định** không? | Consumer và phiên bản hợp đồng |
| Phụ thuộc đang bảo vệ ranh giới nào? | Authorization, transaction, adapter, logging, audit |
| Bên nào có lý do thay đổi khi quy tắc đổi? | Lịch sử PR/commit, test nghiệp vụ, owner |
| Bỏ một tầng có làm tăng coupling không? | Hướng import và số dependency sau sửa |

Một lớp có nhiều lời gọi sang lớp khác **không đủ** để kết luận Inappropriate Intimacy. Có thể nó là **application service** đúng trách nhiệm điều phối. Cần xem caller đang **yêu cầu B làm việc** hay đang **tự làm việc bằng các mảnh state của B**.

## 5. Tình huống xuyên suốt: Checkout và Inventory

Trong ví dụ, một SKU có:

- **onHandQty**: tổng số đơn vị đang có ở kho.
- **reservedQty**: số đơn vị đã được giữ, chưa thể bán cho yêu cầu khác.
- **availableQty = onHandQty - reservedQty**.
- **reservationId**: mã nhận diện một ý định giữ hàng trong phạm vi SKU.
- **quantity**: số nguyên dương cần giữ.

Quy tắc minh họa: số tồn và số giữ là **số nguyên an toàn không âm**, không được giữ nhiều hơn on-hand; cùng reservationId/cùng quantity không được cộng thêm lần hai; cùng reservationId nhưng quantity khác phải báo xung đột.

Những quy tắc này chỉ phục vụ bài học. Hệ thống thật còn cần xử lý nhiều kho, hàng đang về, hết hạn giữ, hoàn reservation, kiểm kê, nhiều SKU trong một đơn và thời hạn idempotency. Đặc biệt, **reserve trong bộ nhớ không tự bảo đảm đúng khi nhiều process cùng ghi database**.

### 5.1. Bản thiết kế trước: Checkout biết cấu trúc Inventory

~~~ts
type UnsafeStock = {
  sku: string;
  onHandQty: number;
  reservedQty: number;
  reservations: Map<string, number>;
};

class UnsafeCheckoutCoordinator {
  reserve(
    stock: UnsafeStock,
    reservationId: string,
    quantity: number
  ): boolean {
    const availableQty = stock.onHandQty - stock.reservedQty;
    if (availableQty < quantity) return false;

    stock.reservations.set(reservationId, quantity);
    stock.reservedQty += quantity;
    return true;
  }
}

const stock: UnsafeStock = {
  sku: "SKU-A",
  onHandQty: 6,
  reservedQty: 0,
  reservations: new Map()
};

const checkout = new UnsafeCheckoutCoordinator();
checkout.reserve(stock, "RES-1", 2);
checkout.reserve(stock, "RES-1", 2);

console.log(stock.reservedQty);           // 4
console.log(stock.reservations.get("RES-1")); // 2
~~~

**Hai lần gọi cùng reservationId** làm bộ đếm tăng hai lần, nhưng Map chỉ có một entry. Bất biến **reservedQty bằng tổng các reservation** đã hỏng. Không phải vì Checkout không biết cú pháp Map; mà vì **Checkout chịu trách nhiệm cập nhật những thứ chỉ Inventory mới có thể quản lý nhất quán**.

Thiết kế này còn cho phép:

- Caller tự đặt **reservedQty = -1** hoặc số vượt on-hand.
- Một worker khác tự gọi **reservations.clear()** mà không chỉnh reservedQty.
- Có nhiều chỗ phải tự kiểm tra đủ hàng, kiểm tra lượng dương và xử lý request trùng.
- Khi Inventory chuyển sang lưu theo **warehouseId**, mọi caller biết cấu trúc cũ đều phải sửa.
- Nếu hai request đọc cùng snapshot rồi cùng ghi, có thể phát sinh **oversell/lost update** ở tầng persistence.

### 5.2. Vì sao một getter mới chưa chắc giải quyết nguyên nhân?

~~~ts
// Không giải quyết được nếu caller vẫn tự cập nhật:
const available = stock.onHandQty - stock.reservedQty;
if (available >= quantity) {
  // Caller vẫn phải nhớ ghi cả Map lẫn bộ đếm.
}
~~~

Thêm **getAvailableQty()** chỉ giấu phép trừ. Nếu Checkout vẫn tự quyết định và sửa **reservations**, bất biến vẫn không có chủ sở hữu rõ. Cần chuyển **hành vi giữ hàng** về ranh giới Inventory, không chỉ che một field.

## 6. Phân tích chính xác nơi sở hữu từng quyết định

| Quyết định hoặc thao tác | Chủ sở hữu phù hợp | Vì sao? |
| --- | --- | --- |
| Người dùng đặt dòng hàng nào? | Checkout/Order use case | Ý định đặt hàng và quy tắc giỏ |
| SKU nào cần giữ và quantity bao nhiêu? | Checkout nêu yêu cầu | Checkout biết dòng hàng của người dùng |
| Có đủ tồn tại thời điểm giữ không? | **Inventory** tại nguồn sự thật | Chỉ Inventory có quyền kiểm soát số lượng nhất quán |
| Một reservationId đã được xử lý chưa? | Inventory/reservation store | Idempotency thuộc thao tác giữ hàng |
| Cập nhật bộ đếm/danh sách reservation | **Inventory** | Đây là chi tiết lưu và bất biến nội bộ |
| Kiểm tra quyền người dùng đối với Order | Application/authorization policy | Phụ thuộc actor, vai trò và ngữ cảnh |
| Ghi transaction, version và outbox | Adapter/repository/application | Cơ chế persistence và phân tán |
| Hiển thị số lượng còn có thể mua | API đọc snapshot/projection | Không được tự coi cache hiển thị là quyền giữ hàng |

Quan hệ **Checkout → Inventory** là cần thiết. Quan hệ **Checkout → field Map và bộ đếm nội bộ của Inventory** thì không nhất thiết cần, vì Checkout chỉ muốn **kết quả của một lệnh giữ hàng**.

~~~mermaid
flowchart LR
  U["Checkout: yêu cầu"] --> P["Inventory contract: reserve"]
  P --> I["Inventory: kiểm tra và cập nhật"]
  I --> S["Nguồn sự thật / transaction"]
  I --> R["Kết quả giữ hàng"]
  R --> U
~~~

Sơ đồ diễn đạt **ranh giới trách nhiệm**, không hàm ý mọi implementation đều là một transaction tự động. Với database thực, contract reserve phải được bảo vệ bằng cơ chế ghi nguyên tử phù hợp.

## 7. Refactoring trong bộ nhớ: Inventory giữ bất biến của chính nó

Đầu tiên, ta tạo một đối tượng quản lý **một SKU trong một phạm vi bộ nhớ**. Nó không công bố Map reservation, chỉ công bố **reserve()** và một snapshot chỉ đọc để quan sát.

### 7.1. API theo ý định thay vì theo field

~~~ts
type ReserveResult =
  | Readonly<{
      status: "reserved";
      reservationId: string;
      availableQty: number;
    }>
  | Readonly<{
      status: "out_of_stock";
      availableQty: number;
    }>;

type StockSnapshot = Readonly<{
  sku: string;
  onHandQty: number;
  reservedQty: number;
  availableQty: number;
}>;

class StockItem {
  private reservedQty = 0;
  private readonly reservations = new Map<string, number>();

  constructor(
    readonly sku: string,
    private readonly onHandQty: number
  ) {
    if (!sku.trim()) throw new Error("INVALID_SKU");
    if (!Number.isSafeInteger(onHandQty) || onHandQty < 0) {
      throw new Error("INVALID_ON_HAND");
    }
  }

  availableQty(): number {
    return this.onHandQty - this.reservedQty;
  }

  reserve(reservationId: string, quantity: number): ReserveResult {
    if (!reservationId.trim()) throw new Error("INVALID_RESERVATION_ID");
    if (!Number.isSafeInteger(quantity) || quantity <= 0) {
      throw new Error("INVALID_QUANTITY");
    }

    const existingQty = this.reservations.get(reservationId);
    if (existingQty !== undefined) {
      if (existingQty !== quantity) {
        throw new Error("RESERVATION_ID_REUSED");
      }
      return {
        status: "reserved",
        reservationId,
        availableQty: this.availableQty()
      };
    }

    if (quantity > this.availableQty()) {
      return {
        status: "out_of_stock",
        availableQty: this.availableQty()
      };
    }

    this.reservedQty += quantity;
    this.reservations.set(reservationId, quantity);

    return {
      status: "reserved",
      reservationId,
      availableQty: this.availableQty()
    };
  }

  snapshot(): StockSnapshot {
    return Object.freeze({
      sku: this.sku,
      onHandQty: this.onHandQty,
      reservedQty: this.reservedQty,
      availableQty: this.availableQty()
    });
  }
}
~~~

**StockItem** giữ Map và bộ đếm ở một nơi; chỉ method **reserve()** quyết định khi nào được thay đổi chúng. Ngoài hợp đồng công khai, caller không cần biết StockItem quản lý reservation bằng Map, mảng, chỉ số hay bảng dữ liệu.

Lưu ý khi đọc code:

- **reserve()** kiểm tra reservationId và quantity trước khi đọc/ghi dữ liệu.
- Một request trùng **cùng ID và quantity** trả trạng thái đã giữ mà không cộng thêm.
- Một ID trùng nhưng **quantity khác** được coi là xung đột.
- Khi không đủ hàng, method không thay đổi state.
- **snapshot()** trả object mới gồm các giá trị nguyên thủy; caller không nắm tham chiếu Map.
- **StockItem** là mô hình minh họa **đồng bộ trong một instance**, chưa phải implementation an toàn xuyên process.

### 7.2. Test hành vi thay vì test field Map

~~~ts
import assert from "node:assert/strict";

const stock = new StockItem("SKU-A", 3);

assert.deepEqual(stock.reserve("RES-1", 2), {
  status: "reserved",
  reservationId: "RES-1",
  availableQty: 1
});

assert.deepEqual(stock.reserve("RES-1", 2), {
  status: "reserved",
  reservationId: "RES-1",
  availableQty: 1
});

assert.deepEqual(stock.reserve("RES-2", 2), {
  status: "out_of_stock",
  availableQty: 1
});

assert.throws(
  () => stock.reserve("RES-1", 1),
  /RESERVATION_ID_REUSED/
);
assert.throws(
  () => stock.reserve("RES-X", -2),
  /INVALID_QUANTITY/
);

const snapshot = stock.snapshot();
assert.deepEqual(snapshot, {
  sku: "SKU-A",
  onHandQty: 3,
  reservedQty: 2,
  availableQty: 1
});
assert.equal(Object.isFrozen(snapshot), true);
~~~

Test kiểm chứng **bất biến và hợp đồng có thể quan sát**. Không cần truy cập trực tiếp **reservations.size** hay **reservedQty** trong class. Nhờ vậy, nếu cài đặt đổi từ Map sang cơ sở dữ liệu nhưng giữ đúng hợp đồng, test nghiệp vụ không bị buộc thay theo chi tiết lưu trữ.

### 7.3. Idempotent effect không nhất thiết đồng nghĩa replay y nguyên response

Trong ví dụ, lần gọi trùng trả **status = reserved** mà không giữ thêm hàng, nhưng **availableQty** là giá trị **hiện tại**, có thể khác lần đầu nếu những request khác đã giữ thêm stock. Nghĩa là hiệu ứng giữ hàng idempotent, **chưa bảo đảm phản hồi được replay giống hệt**.

Nếu hợp đồng yêu cầu retry trả **đúng cùng response** ở thời điểm xử lý đầu tiên, hệ thống cần lưu **kết quả đã chốt** và kiểm tra lại payload theo reservationId. Với một mã reservation dùng chung nhiều SKU hoặc tenant, còn cần định nghĩa **phạm vi duy nhất** của ID thay vì chỉ dựa vào Map trong mỗi StockItem.

## 8. Cộng tác qua một hợp đồng ở ranh giới module

Nếu Inventory chạy dưới dạng dịch vụ riêng hoặc có repository dùng chung nhiều instance, Checkout không nhất thiết cần giữ trực tiếp **StockItem**. Nó có thể phụ thuộc vào một **contract có ý nghĩa**.

~~~ts
type ReserveStockCommand = Readonly<{
  sku: string;
  reservationId: string;
  quantity: number;
}>;

interface StockReservationPort {
  reserve(command: ReserveStockCommand): Promise<ReserveResult>;
}

interface OrderReader {
  findStatus(
    orderId: string
  ): Promise<"draft" | "confirmed" | null>;
}

type ReserveLineCommand = Readonly<{
  orderId: string;
  sku: string;
  reservationId: string;
  quantity: number;
}>;

class CheckoutUseCase {
  constructor(
    private readonly orders: OrderReader,
    private readonly inventory: StockReservationPort
  ) {}

  async reserveLine(command: ReserveLineCommand): Promise<ReserveResult> {
    const status = await this.orders.findStatus(command.orderId);
    if (status !== "draft") {
      throw new Error("ORDER_NOT_DRAFT");
    }

    return this.inventory.reserve({
      sku: command.sku,
      reservationId: command.reservationId,
      quantity: command.quantity
    });
  }
}
~~~

Checkout **biết yêu cầu gì** và biết trạng thái Order nào cho phép bắt đầu quy trình trong mô hình đơn giản. Inventory **biết cách bảo đảm giữ hàng**. Không bên nào cần đọc hoặc sửa Map của bên kia.

**StockReservationPort** là ranh giới có giá trị nếu cần cách ly mạng, database, SDK hoặc mô-đun độc lập. Nếu chương trình nhỏ chỉ có một StockItem trong cùng module, một lời gọi trực tiếp **stock.reserve(...)** có thể rõ hơn tạo interface và adapter. **Không được dựng interface chỉ để tăng số lớp hoặc vì “biết đâu sau này có hệ thống kho thứ hai”.**

### 8.1. Phân biệt thông tin cần thiết và quyền thao tác nội bộ

Checkout được phép cung cấp **sku**, **quantity**, **reservationId**: đó là dữ liệu thiết yếu cho ý định giữ hàng. Nó không được yêu cầu tự gửi **newReservedQty**, **newReservationMap** hoặc **inventoryVersionToOverwrite** tùy ý, vì các giá trị ấy là quyết định bên trong Inventory.

Một API có dạng **setReservedQty(4)** trông đơn giản nhưng buộc caller biết trạng thái và quy tắc cập nhật. **reserve(quantity, id)** thể hiện ý nghĩa nghiệp vụ, có thể chịu trách nhiệm kiểm tra và từ chối.

### 8.2. Đừng nhầm port với cách bảo đảm nguyên tử

Interface **StockReservationPort** chỉ mô tả **hợp đồng**. Nếu adapter triển khai bằng **load → kiểm tra → save bản cũ** mà không có transaction/version, hai process có thể cùng giữ sản phẩm cuối. Hợp đồng phải được thực hiện bằng cơ chế đồng bộ thực sự tại nguồn dữ liệu, không chỉ bằng tên **reserve**.

### 8.3. Cộng tác cần thiết vẫn có thể tạo giao dịch liên hệ nhiều hệ thống

Trong **CheckoutUseCase**, kiểm tra trạng thái Order và giữ stock diễn ra qua hai lời gọi riêng. Nếu Order bị hủy sau khi đọc trạng thái nhưng trước khi giữ stock, chỉ riêng code trên **chưa bảo đảm** nhất quán của toàn quy trình. Hệ thống thật cần thiết kế unit-of-work, phiên bản/order state, saga, expiration của reservation hoặc bù trừ theo yêu cầu. **Encapsulation** giải quyết phụ thuộc nội bộ; **transaction và nhất quán phân tán** là bài toán bổ sung.

## 9. Những điều cần giữ khi chuyển implementation Inventory

Giả sử Inventory đổi từ một **Map** trong bộ nhớ sang cơ sở dữ liệu:

| Điều Checkout có thể tiếp tục dựa vào | Điều Inventory có quyền thay đổi |
| --- | --- |
| Lệnh **reserve** nhận SKU, quantity, reservationId | Map, bảng SQL, cache, lock, version, index |
| Quantity phải là số nguyên dương | Cách kiểm tra và biểu diễn số |
| Không đủ hàng không được tạo reservation thành công | Chiến lược xung đột, transaction, query |
| Cùng reservationId không gây thêm hiệu ứng nếu cùng payload | Nơi lưu idempotency, constraint, thời hạn |
| Kết quả trả về trạng thái theo hợp đồng | Tên field nội bộ, biểu diễn stock theo warehouse |
| Lỗi có ý nghĩa và được tài liệu hóa | Cách ánh xạ lỗi SDK/database sang lỗi domain |

Một sự thay đổi **thật sự về hợp đồng** có thể yêu cầu Checkout sửa. Ví dụ khi người dùng cần chọn kho hoặc đặt hàng theo nhiều nguồn cung, **warehouseId** có thể trở thành dữ liệu nghiệp vụ mới. Khi đó việc đổi API là hợp lý, không phải bằng chứng mọi quan hệ giữa hai thành phần đều sai.

## 10. Kỹ thuật refactoring: chuyển quyền quyết định chứ không chỉ che field

Các kỹ thuật liên quan có mục tiêu khác nhau:

| Kỹ thuật | Dùng khi | Cần thận trọng |
| --- | --- | --- |
| **Encapsulate Field** | Một field quan trọng bị sửa tùy ý | Getter/setter chung có thể vẫn cho phép phá bất biến |
| **Encapsulate Collection** | Caller được trực tiếp sửa array/Map thuộc chủ sở hữu | Trả tham chiếu mutable sẽ làm lộ internal |
| **Move Method / Move Function** | Caller tự thực hiện quy tắc thuộc đối tượng khác | Chỉ move phần quyết định đúng nơi, không kéo cả hạ tầng |
| **Hide Delegate** | Caller phải điều hướng sâu qua nhiều object để thực hiện một thao tác ổn định | Tránh tạo facade chỉ chuyển tiếp không có ý nghĩa |
| **Introduce Interface/Port** | Cần cách ly hạ tầng, module độc lập hoặc hợp đồng bên ngoài | Interface không tự tạo nguyên tử hay trách nhiệm |
| **Extract Class** | Một nhóm dữ liệu/hành vi có vòng đời và lý do thay đổi riêng | Không tạo Data Class mới chỉ mang field public |
| **Create Immutable Snapshot/DTO** | Consumer cần đọc dữ liệu nhiều field mà không sửa state | Snapshot có thể cũ; không dùng nó để ghi đè nguồn sự thật |
| **Inline Class/Function** | Một tầng chỉ chuyển tiếp và không còn hợp đồng riêng | Giữ adapter/security/public boundary cần thiết |

**Encapsulate Field** không chỉ đổi **stock.reservedQty** thành **stock.getReservedQty()** và **stock.setReservedQty()**. Nếu bất biến yêu cầu kiểm tra số lượng và cập nhật reservation cùng lúc, phải có **hành vi cấp cao hơn** như **reserve()**.

### 10.1. Cách tổ chức refactoring từng bước

1. Tìm tất cả nơi đọc/ghi trực tiếp **reservedQty** và **reservations**.
2. Viết test đặc trưng cho giữ hàng thành công, thiếu hàng, ID lặp và lỗi không đổi state.
3. Tạo **StockItem.reserve()** với hợp đồng rõ, trước hết dùng ở một caller.
4. Chuyển các caller còn lại qua hợp đồng mới; đảm bảo không còn đường ghi Map trực tiếp.
5. Giới hạn quyền truy cập state nội bộ và bỏ các getter/setter không còn cần thiết.
6. Nếu có nhiều process, triển khai **reserveAtomic** đúng tại repository/database và kiểm thử giao dịch cạnh tranh.
7. Chỉ xóa API cũ sau khi kiểm tra public consumer, versioning và adapter tương thích.

Từng bước cần **compile/test/read diff**. Không nên đồng thời đổi chính sách tồn kho, tên trường JSON, cách tính tổng và cơ chế ORM chỉ vì đang refactor Inappropriate Intimacy.

## 11. Quan hệ cần thiết giữa nhiều trách nhiệm: không phải mọi lời gọi đều sai

Một **application service** thường làm nhiều việc mà không thuộc riêng một entity:

~~~ts
interface OrderRepository {
  load(id: string): Promise<Order | null>;
  save(order: Order): Promise<void>;
}

interface ShipmentAdapter {
  createLabel(orderId: string, destination: string): Promise<string>;
}

class ShipmentUseCase {
  constructor(
    private readonly orders: OrderRepository,
    private readonly shipping: ShipmentAdapter
  ) {}

  async execute(orderId: string): Promise<void> {
    const order = await this.orders.load(orderId);
    if (!order) throw new Error("ORDER_NOT_FOUND");

    const tracking = await this.shipping.createLabel(
      order.id,
      order.destinationCountry
    );
    order.recordShipment(tracking);
    await this.orders.save(order);
  }
}
~~~

**Order** trong đoạn này là **kiểu miền giả định** có các hợp đồng **id**, **destinationCountry**, **recordShipment**; không phải định nghĩa đầy đủ để ghép ngay vào ví dụ StockItem. Use case biết Order cần được lưu và hãng vận chuyển tạo nhãn, nhưng nó **không cần sửa trực tiếp Order.phase**, **Order.events** hoặc cache SDK.

Đây là cộng tác có thể hợp lý. Tuy nhiên, đoạn mã chỉ minh họa **phân chia trách nhiệm**; việc **createLabel** có thể là tác dụng phụ không thể rollback, và **save** có thể thất bại. Sản phẩm thật cần chiến lược idempotency, thất bại phân tán, transaction/outbox hoặc saga phù hợp, không mặc nhiên xem đoạn code là luồng giao hàng hoàn chỉnh.

### 11.1. Không chuyển cả use case vào một entity

Nếu chuyển **ShipmentUseCase.execute()** vào Order để “bớt phụ thuộc giữa hai class”, Order sẽ phải import repository, adapter mạng và xử lý retry. Số dòng ở use case giảm nhưng **coupling của domain với hạ tầng tăng**. Cần giữ **quy tắc chuyển trạng thái** ở Order, còn **điều phối nhiều thành phần** ở application.

### 11.2. Không giấu dữ liệu chỉ để cấm mọi getter

Use case có thể cần **order.id** và **order.destinationCountry** để gọi adapter. Chúng có thể là **hợp đồng dữ liệu có chủ đích**, ổn định và chỉ đọc. Không nhất thiết phải tạo **order.shippingDetails().address().country()** hoặc method cấp cao cho mọi thao tác đọc. Nếu càng giấu lại càng buộc nhiều bước điều hướng, thiết kế có thể khó hiểu hơn.

## 12. Law of Demeter và “Tell, Don't Ask”: hướng dẫn, không phải luật cấm

Hai nguyên tắc thường được dùng để suy nghĩ về Inappropriate Intimacy:

**Law of Demeter** thường khuyến khích một đối tượng giao tiếp với những cộng tác viên trực tiếp thay vì đi xuyên nhiều cấu trúc bên trong của cộng tác viên ấy. **Tell, Don't Ask** khuyến khích yêu cầu đối tượng thực hiện một hành vi thuộc trách nhiệm của nó, thay vì lấy dữ liệu rồi tự quyết định thay.

### 12.1. Cách dùng đúng

Thay vì:

~~~ts
// Caller chịu trách nhiệm về chi tiết Inventory.
const enough =
  stock.onHandQty - stock.reservedQty >= requestedQty;
~~~

hãy xem xét:

~~~ts
// Caller yêu cầu một hành động có ngữ nghĩa.
const result = item.reserve("RES-12", requestedQty);
~~~

**item** ở đây là instance **StockItem** của ví dụ phía trên. Quan trọng nhất không phải số dấu chấm, mà là **ai có quyền giữ hàng và ai kiểm soát bất biến**.

### 12.2. Khi “Ask” là việc đúng

Một trang báo cáo hỏi **order.status** hoặc lấy **OrderSummaryDto** là điều bình thường. Người dùng cần xem thông tin; không phải mọi truy vấn đều phải được đổi thành lệnh “hãy làm gì đó”. Trong cách tiếp cận CQRS hoặc read-model, **query data** có thể được thiết kế cho việc đọc và hiển thị một cách công khai.

### 12.3. Khi “Tell” quá mức lại là sai

Không nên chuyển toàn bộ tính thuế, phân quyền và tạo nhãn vận chuyển vào Order chỉ vì muốn caller nói **order.processEverything()**. Khi hành vi phụ thuộc nhiều đối tượng hoặc hệ thống ngoài, **policy/application service** có thể là nơi phù hợp.

## 13. Chuỗi gọi dài và ranh giới dữ liệu

Một chuỗi:

~~~ts
const postalCode = order
  .shipping
  .address
  .postalCode;
~~~

có thể là smell nếu **order.shipping.address** là cấu trúc nội bộ dễ đổi và hàng chục nơi đang phụ thuộc. Nhưng nếu **order** trong ví dụ là **JSON DTO công khai** với schema đã version hóa, các field trên là hợp đồng và truy cập ấy hoàn toàn hợp lệ trong lớp mapping.

### 13.1. Phân biệt khi dùng DTO

| Trường hợp | Đánh giá |
| --- | --- |
| UI đọc **responseDto.shipping.address.postalCode** đúng schema | Cộng tác qua hợp đồng dữ liệu |
| Domain service đi qua ORM lazy proxy rồi sửa **customer.profile.contacts[0]** | Nghi phụ thuộc cấu trúc/aliasing |
| Mapper chuyển **Order** sang response DTO | Cần đọc thông tin; mapper được chủ đích biết cả hai hình dạng |
| Checkout tự lọc **inventory.reservations.values()** để quyết định còn hàng | Nghi lấy chi tiết nội bộ làm nguồn quyết định |
| Báo cáo đọc một projection được tối ưu cho truy vấn | Thường hợp lý nếu không dùng để tự thay đổi nguồn sự thật |

**DTO có field công khai không phải Data Class smell một cách tự động.** Nó được thiết kế để truyền dữ liệu, còn một entity cần bảo vệ bất biến có thể yêu cầu quyền truy cập chặt hơn.

### 13.2. Encapsulate Collection phải tránh lộ alias

~~~ts
// Ví dụ xấu: trả Map nội bộ cho caller.
class LeakyRegistry {
  private readonly entries = new Map<string, number>();

  getEntries(): Map<string, number> {
    return this.entries;
  }
}

const registry = new LeakyRegistry();
registry.getEntries().set("external", 99);
~~~

**private** trên field không giúp nếu method trả **cùng tham chiếu mutable**. Caller có thể sửa Map mà không đi qua API chủ sở hữu. Có thể trả **snapshot** hoặc cung cấp method truy vấn có ý nghĩa. Tuy nhiên, **snapshot** có chi phí tạo bản sao và có thể cũ; nếu cần dữ liệu lớn hoặc cập nhật liên tục, thiết kế API phải theo đặc tính sử dụng thay vì copy mù quáng.

## 14. Kế thừa, protected state và thiết kế extension point

Inappropriate Intimacy không chỉ xảy ra giữa các object độc lập. Nó còn xuất hiện khi lớp con phụ thuộc quá sâu vào nội bộ lớp cha:

~~~ts
class BaseReportWriter {
  protected buffer: string[] = [];
  protected cursor = 0;

  protected appendRaw(text: string): void {
    this.buffer.push(text);
    this.cursor += text.length;
  }
}

class CsvReportWriter extends BaseReportWriter {
  writeCell(text: string): void {
    this.buffer.push(text); // Bỏ qua cập nhật cursor.
  }
}
~~~

Lớp con được quyền chạm **protected buffer** nhưng có thể làm mất bất biến **cursor phải khớp với dữ liệu đã ghi**. Nếu lớp cha thay representation của buffer, các subclass cũng phải sửa.

Một phương án là **giới hạn extension point ở method có hợp đồng**, chẳng hạn lớp con gọi **appendRaw** thay vì sửa buffer; hoặc ưu tiên composition khi subclass không thật sự là một quan hệ “is-a”. Nhưng nếu framework chủ ý công bố protected hooks ổn định và có tài liệu, dùng chúng **không tự động sai**.

### 14.1. Khi nào composition phù hợp hơn inheritance?

- Lớp con chỉ cần **một khả năng** của lớp cha, không phải toàn bộ vòng đời.
- Subclass phải override nhiều method rỗng hoặc đọc/sửa field protected để chạy đúng.
- Đổi implementation của lớp cha thường xuyên làm lớp con hỏng.
- Có thể thay bằng một collaborator rõ hợp đồng: **Writer**, **Renderer**, **Formatter**.

Không nên chuyển mọi inheritance thành composition chỉ vì thấy protected: hãy kiểm tra framework, hợp đồng mở rộng và test của các subclass hiện hữu.

## 15. Rò rỉ chi tiết hạ tầng qua interface

Một interface có thể tồn tại nhưng vẫn **bắt caller biết cài đặt**:

~~~ts
// Kiểu dữ liệu giả định gắn chặt với một driver cụ thể.
type DriverDocument = {
  id: string;
  rawDbState: unknown;
  internalVersion: number;
};

interface OrderStorageTooSpecific {
  findRaw(id: string): Promise<DriverDocument | null>;
  updateRaw(document: DriverDocument): Promise<void>;
}
~~~

Nếu use case chỉ cần **đọc Order và lưu thay đổi theo hợp đồng**, việc đưa **rawDbState** và định dạng document của driver qua ranh giới làm phụ thuộc vào hạ tầng. Một **OrderRepository** có thể cung cấp entity/snapshot hợp lệ và cách save phát hiện xung đột được nêu trong hợp đồng.

### 15.1. Không phải mọi kiểu kỹ thuật lộ ra đều sai

Ở **infrastructure layer**, một repository adapter thao tác với SQL row và transaction session là hợp lý. Không nên cố giấu SQL khỏi chính module lưu trữ. Vấn đề là **đối tượng nào cần biết** chi tiết ấy và **lý do thay đổi của tầng nào** sẽ bị lan truyền.

### 15.2. Contract phải mô tả cả lỗi và ranh giới consistency

Một interface **reserve()** không chỉ cần tên method. Hợp đồng phải nêu:

- Khi nào trả **reserved**, **out_of_stock** hoặc lỗi xung đột.
- Cách xử lý cùng reservationId và payload khác.
- Những trường hợp nào là lỗi đầu vào, lỗi hạ tầng hoặc retryable conflict.
- Quyền bảo đảm nguyên tử trong phạm vi nào: một SKU, nhiều SKU hay một transaction?
- Khả năng đọc dữ liệu cũ, retry và các tác dụng phụ đã xảy ra.

Nếu contract mơ hồ, caller vẫn phải biết **implementation cụ thể** để đoán hành vi, dù interface nhìn rất “đẹp”.

## 16. Kiểm soát tính đồng thời: đóng gói chưa đủ

**StockItem.reserve()** ở phần 7 chạy đồng bộ trong một instance, nên không bị xen kẽ giữa các câu lệnh của cùng một event loop. Nhưng hệ thống thật có thể có nhiều HTTP worker hoặc nhiều process, mỗi process nạp **một bản sao StockItem** từ cùng bản ghi database.

Hai bản sao đều có thể tự kiểm tra đúng rồi cùng lưu trạng thái dựa trên dữ liệu cũ. Đây là **lost update / oversell**. Ranh giới nghiệp vụ đúng phải được hỗ trợ bằng ranh giới ghi nhất quán phù hợp.

### 16.1. Conditional update cho một SKU

~~~sql
-- Ví dụ SQL theo hướng PostgreSQL; adapter cần kiểm tra số hàng được cập nhật.
UPDATE inventory
SET available_qty = available_qty - :quantity,
    version = version + 1
WHERE sku = :sku
  AND available_qty >= :quantity
RETURNING version, available_qty;
~~~

Thao tác giảm có điều kiện tránh kiểu **load → check → save snapshot cũ** không kiểm soát. Nhưng nếu còn phải tạo reservation record, cần xét **transaction** cho cả hai thao tác.

### 16.2. Ghi reservation và idempotency cùng ranh giới thích hợp

Giải pháp thật thường cần **unique constraint** theo reservationId đúng phạm vi và **transaction** để:

1. Phát hiện lệnh đã xử lý hoặc claim ID mới.
2. Kiểm tra/giảm tồn kho theo điều kiện hiện hành.
3. Ghi reservation và kết quả.
4. Commit hoặc rollback toàn bộ thay đổi cần nguyên tử.

Nếu chỉ kiểm tra Map ở application nhưng không có constraint ở database, hai process có thể cùng xử lý một requestId. Nếu cần đặt giữ nhiều SKU cùng một đơn, cần xác định transaction và chính sách rollback toàn đơn. Nếu event cần phát sau commit, cân nhắc **outbox** và consumer idempotent.

**Kết luận quan trọng:** chuyển logic vào chủ sở hữu giải quyết **phân tán trách nhiệm**; database transaction, optimistic concurrency và idempotency giải quyết **tính đúng của các lần ghi cạnh tranh**. Hai nhóm biện pháp hỗ trợ nhau, không thay thế nhau.

## 17. Test ranh giới hợp đồng, không khóa chi tiết cài đặt

### 17.1. Test ở mức StockItem

Unit test phần 7 kiểm chứng:

- Reservation hợp lệ được tạo một lần.
- Thiếu hàng không đổi số lượng.
- ID lặp cùng payload không nhân đôi hiệu ứng.
- ID lặp khác payload bị từ chối.
- Snapshot công bố thông tin cần đọc nhưng không phơi Map nội bộ.

Các test này vẫn có giá trị khi refactor cấu trúc nội bộ của StockItem, miễn hợp đồng và giả định giữ nguyên.

### 17.2. Một fake để kiểm tra Checkout gọi đúng contract

~~~ts
class RecordingInventory implements StockReservationPort {
  received?: ReserveStockCommand;

  async reserve(command: ReserveStockCommand): Promise<ReserveResult> {
    this.received = command;
    return {
      status: "reserved",
      reservationId: command.reservationId,
      availableQty: 2
    };
  }
}

const inventory = new RecordingInventory();
const orders: OrderReader = {
  async findStatus(id: string) {
    return id === "ORD-1" ? "draft" as const : null;
  }
};

const useCase = new CheckoutUseCase(orders, inventory);
const result = await useCase.reserveLine({
  orderId: "ORD-1",
  sku: "SKU-A",
  reservationId: "RES-1",
  quantity: 1
});

assert.equal(result.status, "reserved");
assert.deepEqual(inventory.received, {
  sku: "SKU-A",
  reservationId: "RES-1",
  quantity: 1
});
~~~

Test này xác minh Checkout **chuyển đúng ý định đến Inventory**; không cần giả định Inventory đang dùng Map hay SQL. Đây không phải integration test về concurrency hoặc transaction.

### 17.3. Integration và contract test với adapter thật

| Tình huống | Bằng chứng cần thu |
| --- | --- |
| Hai reservationId khác nhau cùng giữ sản phẩm cuối | Chỉ một request thành công |
| Một requestId được retry sau timeout | Không trừ tồn hoặc tạo reservation lần hai |
| Hai payload khác dùng cùng ID | Bị từ chối hoặc xử lý theo hợp đồng định nghĩa |
| Lỗi khi tạo reservation sau khi giảm tồn | Không lưu trạng thái nửa vời |
| Chuyển Inventory từ Map sang SQL | Checkout không cần biết schema lưu trữ |
| Đổi version schema/API | Consumer ngoài được chuyển theo kế hoạch tương thích |
| Adapter mất kết nối giữa các bước | Cơ chế retry/reconciliation không tạo hiệu ứng ngoài ý muốn |

Không nên viết test kiểu **“Inventory phải có Map với ba key”** nếu Map không phải hợp đồng. Những test như vậy khóa chặt vào chi tiết và khiến thay cài đặt hợp lệ bị xem là lỗi.

### 17.4. Characterization test khi hệ thống cũ đã có hành vi xấu

Nếu code cũ cộng stock hai lần cho cùng reservationId, có thể ghi lại bằng test để **chứng minh nguyên nhân**. Nhưng đừng giữ kết quả sai làm kỳ vọng nghiệp vụ lâu dài. Sau khi xác nhận cần idempotency, viết test đích về **hiệu ứng chỉ diễn ra một lần** và phân biệt thay đổi nghiệp vụ với refactoring cấu trúc trong quá trình review.

## 18. Đánh giá chi phí và lựa chọn nơi giữ ranh giới

Giảm phụ thuộc nội bộ thường tạo lợi ích, nhưng cũng có chi phí:

| Lựa chọn | Lợi ích | Điều cần cân nhắc |
| --- | --- | --- |
| Một method nghiệp vụ như **reserve()** | Ít đường ghi state, dễ bảo vệ bất biến | Contract phải đủ rõ và được thực thi nguyên tử đúng phạm vi |
| Trả snapshot chỉ đọc | Consumer quan sát mà không sửa state | Sao chép/serialization, snapshot có thể cũ |
| Dùng interface/port | Cách ly module, adapter hoặc dịch vụ độc lập | Có thể tăng lớp trung gian nếu chỉ một dependency đơn giản |
| Tạo mapper giữa domain và DTO | Tránh rò rỉ schema, kiểm soát field public | Chi phí bảo trì mapping và versioning |
| Dùng aggregate lớn hơn | Có thể bảo vệ bất biến liên quan | Không nên tạo Large Class ôm nhiều lý do thay đổi |
| Chuyển method về chủ sở hữu | Tăng cohesion của quy tắc | Tránh kéo I/O/presentation vào domain |
| Giữ quan hệ cộng tác trực tiếp | Ít tầng, dễ lần theo luồng | Phải dùng hợp đồng ổn định, không thao tác state ngoài |

### 18.1. Các chỉ số chỉ là tín hiệu

- **Số field/collection của B mà A đọc hoặc ghi:** có xu hướng phải biết quá nhiều chi tiết không?
- **Số nơi cập nhật cùng một bất biến:** có nguy cơ các caller bỏ sót bước không?
- **Số file sửa khi B đổi implementation nhưng giữ API:** phụ thuộc nội bộ có lan rộng không?
- **Fan-out/CBO/coupling:** dependency tăng theo trách nhiệm hay do rò rỉ implementation?
- **Số test phụ thuộc dữ liệu private hoặc cấu trúc Map/Array:** test có khóa cài đặt không?
- **Thời gian review, lỗi hồi quy, sự cố trạng thái không nhất quán:** lợi ích thay đổi có thực không?

Không có ngưỡng “hơn ba dấu chấm là smell” hay “hai lớp biết nhau là coupling xấu”. Nên dùng **một tình huống thay đổi thực và contract test** để đánh giá.

## 19. Quan hệ với năm code smell cốt lõi

| Code smell | Liên hệ với Inappropriate Intimacy | Kiểm chứng trước khi sửa |
| --- | --- | --- |
| **Long Method** | Một use case dài phải tự điều khiển từng bước cập nhật nội bộ của thành phần khác | Có bước nào thực sự là hành vi của Inventory/Order để Move không? |
| **Large Class** | Một “manager” chung biết và sửa state của nhiều entity, hoặc entity bị chuyển quá nhiều trách nhiệm | Những quy tắc nào có cùng lý do thay đổi? |
| **Duplicate Code** | Nhiều consumer tự tính **available = onHand - reserved** và thao tác reservation | Đây có cùng một bất biến và nên có một nguồn sở hữu không? |
| **Feature Envy** | Một method ở A dùng sâu dữ liệu B để quyết định điều B sở hữu | Nên Move Method hay đó là application/policy có trách nhiệm riêng? |
| **Shotgun Surgery** | B đổi lưu trữ Map sang SQL làm nhiều caller phải sửa | Có thể giữ contract và giấu representation của B không? |

**Inappropriate Intimacy** cũng liên quan **Data Class**, **Message Chains**, **Middle Man** và **Speculative Generality**. Nhưng cách chữa không phải tự động tạo nhiều facade hay interface: chúng có thể làm luồng khó hiểu hơn nếu không mang một trách nhiệm hoặc hợp đồng thực.

### 19.1. Feature Envy và Inappropriate Intimacy có điểm khác

**Feature Envy** thường nhấn mạnh **một method đang quan tâm dữ liệu của nơi khác hơn dữ liệu của chính nó**. **Inappropriate Intimacy** nhấn mạnh **mức độ hiểu và phụ thuộc qua ranh giới**, gồm field, state, quy trình và cài đặt. Hai smell có thể cùng xuất hiện nhưng không luôn đồng nghĩa. Một mapper hợp lệ có thể đọc nhiều field mà không vi phạm trách nhiệm; một lớp con phụ thuộc protected buffer có thể quá thân mật dù chỉ truy cập một field.

## 20. Các sai lầm khi chữa phụ thuộc chi tiết nội bộ

**“Hai lớp gọi nhau nhiều tức là thiết kế sai.”** Không chắc. Các thành phần cộng tác qua API ổn định có thể rất hợp lý. Cần xem nội dung phụ thuộc và lý do thay đổi.

**“Chỉ cần giấu field bằng getter/setter.”** Chưa đủ nếu caller vẫn có thể tự chỉnh state phá bất biến. Một lệnh có nghĩa như **reserve()** tốt hơn một chuỗi setter trong ví dụ Inventory.

**“Có interface tức là đã tách khỏi implementation.”** Sai nếu interface trả ORM entity, Map nội bộ hoặc kiểu lỗi SDK và buộc caller biết cấu trúc cụ thể. Contract có ý nghĩa mới là điều quan trọng.

**“Luật Demeter cấm mọi chuỗi dấu chấm.”** Không đúng. Truy cập field của DTO công khai được version hóa có thể đúng; vấn đề là **đi qua cấu trúc nội bộ dễ đổi** để tự ra quyết định.

**“Tell, Don't Ask nghĩa là entity phải làm mọi thứ.”** Không. Application service, adapter và policy vẫn có trách nhiệm riêng; domain không nên biết HTTP, SQL hoặc template chỉ vì một method dùng nhiều dữ liệu.

**“Readonly bảo đảm không có caller thay đổi state.”** Không luôn. **Readonly** trong TypeScript chủ yếu là ràng buộc compile-time; không ngăn một object mutable bị lộ alias hoặc bị ghi từ JavaScript runtime. **Object.freeze** cũng chỉ đóng băng nông nếu object lồng nhau.

**“Đóng gói giúp loại bỏ race condition.”** Không tự động. Hai instance có thể cùng đọc snapshot cũ và ghi chồng lấn ở database; cần transaction/version/idempotency phù hợp.

**“Xóa lớp trung gian luôn giảm coupling.”** Không nhất thiết. Xóa adapter hạ tầng để application gọi thẳng SDK có thể làm coupling tăng, dù số file giảm.

**“Tạo UniversalService để tránh các lớp biết nhau.”** Có thể làm trách nhiệm còn mơ hồ hơn. Nên ưu tiên hợp đồng rõ giữa các chủ sở hữu thực, tránh tổng quát hóa dự đoán.

## 21. Bài tập và gợi ý phân tích

### Bài tập 1. Phân biệt cộng tác và thao tác nội bộ

Một **CheckoutUseCase** gọi **inventory.reserve(sku, qty, id)**; một phiên bản khác đọc **inventory.reservedQty**, sửa **reservations** rồi gọi **save()**.

**Gợi ý:** Phiên bản đầu cộng tác qua một hành vi có chủ sở hữu. Phiên bản hai biết cấu trúc và thực thi bất biến của Inventory, dễ sai khi representation hoặc quy tắc thay đổi. Cần test lệnh trùng, thiếu hàng và transaction.

### Bài tập 2. Chuỗi getter có phải smell?

~~~ts
const customerCity = responseDto
  .customer
  .contact
  .address
  .city;
~~~

**Gợi ý:** Nếu **responseDto** là schema public hợp lệ và đây là UI render, chuỗi có thể bình thường. Nếu domain service dùng chính chuỗi ấy để ra quyết định dựa trên model nội bộ, cần kiểm tra contract ổn định hoặc một truy vấn có nghĩa hơn. Không đánh giá bằng số dấu chấm.

### Bài tập 3. Getter che một phép tính nhưng chưa che thao tác

Inventory có **getAvailableQty()**; Checkout gọi getter, kiểm tra còn hàng rồi **setReservedQty(getReservedQty() + qty)**.

**Gợi ý:** Việc giữ hàng vẫn gồm **đọc-kiểm tra-ghi** ở caller và có thể race; getter không bảo vệ bất biến. Chuyển hành vi giữ hàng về một thao tác có hợp đồng và bảo đảm nguyên tử phù hợp nguồn lưu.

### Bài tập 4. Một adapter ít dòng

**EmailProviderAdapter** chỉ nhận email request, đổi sang payload SDK và ánh xạ lỗi; một người muốn xóa để use case gọi SDK trực tiếp.

**Gợi ý:** Adapter có trách nhiệm cách ly hạ tầng và chuyển hợp đồng; ít dòng không đủ kết luận “middleman vô ích”. Nếu bỏ, dependency của use case vào nhà cung cấp và kiểu lỗi SDK có thể tăng.

### Bài tập 5. Subclass sửa protected state

**BaseReportWriter** quản lý buffer và cursor. Subclass sửa buffer nhưng quên cursor nên kết quả lỗi.

**Gợi ý:** Lớp con phụ thuộc nội bộ của lớp cha. Cân nhắc bảo vệ representation, công bố các hook có hợp đồng như **appendRaw**, hoặc dùng composition nếu quan hệ kế thừa không phù hợp. Kiểm tra yêu cầu extension của framework trước khi sửa.

### Bài tập 6. Snapshot phục vụ báo cáo

Một báo cáo cần đọc **onHandQty**, **reservedQty** và **availableQty** theo thời điểm tạo báo cáo. Nhóm muốn cấm mọi method đọc số liệu để “không phụ thuộc dữ liệu”.

**Gợi ý:** Báo cáo có nhu cầu hợp lệ về dữ liệu; có thể cung cấp **StockSnapshot DTO** bất biến theo hợp đồng. Không nên buộc báo cáo gọi nhiều method có tác dụng phụ chỉ để tránh getter. Cần xác định snapshot có thể trễ bao lâu và không dùng nó làm quyết định giữ hàng.

### Bài tập 7. Transaction ở sai tầng

Checkout chuyển logic giữ hàng vào **StockItem.reserve()** nhưng mỗi request nạp một StockItem từ SQL, sửa trong bộ nhớ rồi ghi cả bản ghi không kiểm tra version.

**Gợi ý:** Đã cải thiện ownership nhưng chưa bảo vệ concurrency tại database. Cần conditional update, optimistic locking hoặc transaction đúng phạm vi và test hai request cạnh tranh cùng SKU.

### Bài tập 8. Hai quy tắc khác nhau cùng dùng dữ liệu

**ShippingPolicy** cần địa chỉ giao hàng, còn **TaxPolicy** cần quốc gia và loại hàng. Có nên chuyển cả hai method vào Order chỉ vì chúng đọc nhiều field của Order?

**Gợi ý:** Không tự động. Hai policy có lý do thay đổi khác nhau, có thể thuộc những thành phần riêng. Order nên công bố thông tin hoặc value object phù hợp; application điều phối, tránh entity phụ thuộc vào luật thuế và adapter hãng vận chuyển.

### Bài tập 9. Refactor mà phá public API

Một module ngoài đang gọi **stock.getReservations()** để xuất báo cáo. Nhóm thay bằng **reserve()**, xóa getter ngay khiến consumer không biên dịch.

**Gợi ý:** Kiểm tra hợp đồng và phân biệt **đọc báo cáo** với **sửa reservation**. Có thể thêm **read-only projection API** hoặc adapter tương thích, chuyển consumer theo kế hoạch rồi mới bỏ getter mutable. Không được âm thầm phá schema hoặc phương thức public đang dùng.

## 22. Checklist review một quan hệ cộng tác

Trước khi đổi thiết kế, kiểm tra:

1. **A cần yêu cầu B thực hiện điều gì?** Có thể nói thành một hành vi có nghĩa không?
2. **A đang biết gì về B?** Dữ liệu hợp đồng hay Map, cache, protected state và thuật toán nội bộ?
3. **Ai bảo vệ các bất biến của B?** Có đường nào cập nhật bypass không?
4. **Nếu B đổi cách lưu nhưng giữ cùng hành vi**, A có buộc sửa không?
5. **Phụ thuộc này thuộc tầng nào?** Domain, application, presentation hay adapter?
6. **Đọc dữ liệu có thực sự hợp lệ?** Có nên trả DTO/snapshot được version hóa không?
7. **Có contract thật không?** Mỗi kết quả/lỗi, concurrency và retry được định nghĩa thế nào?
8. **Refactoring có tạo thêm lớp rỗng hoặc interface dự đoán không?**
9. **Public consumer, serializer, ORM và cấu hình DI** có cần lộ trình tương thích không?
10. **Test nào bảo vệ kết quả, lỗi, side effect, trạng thái sau lỗi và xung đột ghi?**

Nếu phần lớn câu trả lời cho thấy caller đang **tự thực thi các bước của đối tượng khác**, hãy cân nhắc di chuyển hành vi và đóng gói cấu trúc. Nếu caller chỉ đang **yêu cầu một khả năng hoặc đọc dữ liệu công bố theo hợp đồng**, có thể đó là cộng tác cần thiết, không phải smell.

## 23. Tổng kết

**Inappropriate Intimacy không phải việc hai thành phần biết và gọi nhau; đó là việc một thành phần biết quá nhiều về cách thành phần khác lưu, điều khiển và cập nhật trạng thái.** Sự khác biệt quan trọng là **phụ thuộc vào hợp đồng có nghĩa** so với **phụ thuộc vào representation và quy trình nội bộ**.

Ví dụ Checkout và Inventory cho thấy: **“giữ hai sản phẩm”** là một yêu cầu cộng tác hợp lệ; **tự sửa Map reservation và reservedQty** là chiếm quyền quyết định của Inventory, dễ phá bất biến và lan truyền thay đổi. Giải pháp có thể là **Move Method, Encapsulate Field/Collection, hợp đồng reserve(), adapter/port hoặc snapshot chỉ đọc**, nhưng mỗi lựa chọn phải có trách nhiệm rõ và được kiểm chứng bằng test.

Đừng giấu tất cả dữ liệu, tạo interface cho mọi class hay chuyển toàn bộ luồng ứng dụng vào entity. **Thiết kế tốt giữ lại sự cộng tác cần thiết, giới hạn điều mỗi thành phần phải biết về nội bộ của nhau, bảo vệ bất biến ở đúng chủ sở hữu và cho phép thay đổi cách cài đặt mà không kéo theo sửa chữa dây chuyền**.
