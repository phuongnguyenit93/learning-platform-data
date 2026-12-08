# Đóng gói dữ liệu cùng quy tắc bảo vệ trạng thái hợp lệ

**Đóng gói (encapsulation)** không đơn thuần là đổi thuộc tính `public` thành `private` rồi tạo `get`/`set`. Mục tiêu là đặt **dữ liệu và các quy tắc quyết định dữ liệu được phép thay đổi như thế nào** trong cùng một ranh giới trách nhiệm. Mọi đường ghi vào trạng thái đều phải đi qua ranh giới đó, nhờ vậy các thành phần khác khó vô tình tạo ra đối tượng bất hợp lệ.

Trong chương **Nền tảng thiết kế** của học phần Code Smell, tư duy này giúp nhận diện những dấu hiệu như *Data Class* (chủ yếu chứa dữ liệu và setter), *Feature Envy* (phương thức bên ngoài xử lý quá nhiều dữ liệu của đối tượng khác), *Duplicate Code* (kiểm tra nghiệp vụ lặp khắp nơi) và *Shotgun Surgery* (đổi một quy tắc nhưng phải sửa nhiều caller). Đó là những tín hiệu để điều tra, không phải lý do bắt buộc mọi đối tượng đều phải trở thành một lớp lớn.

Bài học trả lời bốn câu hỏi: **trạng thái hợp lệ là gì, ai có quyền thay đổi nó, ranh giới nào nên giữ quy tắc và làm sao kiểm chứng việc đóng gói có thực sự giúp ích?**

## 1. Bất biến: điều gì luôn phải đúng?

**Bất biến (invariant)** là một điều kiện cần đúng ở mọi trạng thái mà đối tượng cho phép quan sát sau khi một thao tác công khai kết thúc thành công. Với một `Order`, ta tạm xác định quy tắc nghiệp vụ:

1. Mỗi dòng hàng có `sku` không rỗng; `quantity` là số nguyên dương; `unitPrice` là số nguyên không âm tính bằng VND.
2. Mỗi `sku` xuất hiện tối đa một lần trong đơn. Để nhất quán, ví dụ chuẩn hóa SKU bằng `trim()` và so sánh phân biệt chữ hoa/chữ thường.
3. Tổng tiền của các dòng là số nguyên an toàn của JavaScript (`Number.isSafeInteger`); không chấp nhận phép nhân hoặc tổng vượt giới hạn biểu diễn chính xác.
4. Đơn ở trạng thái `draft` có thể thêm dòng và sửa số lượng. Khi `submitted`, nội dung đơn không được thay đổi.
5. Chỉ được chuyển `draft → submitted` khi đơn có ít nhất một dòng; không cho submit hai lần.

Các quy tắc này do **ngữ cảnh ví dụ** đặt ra. Một hệ thống thực có thể gộp SKU trùng, cho phép hàng miễn phí, có thêm trạng thái `paid`, `cancelled` hoặc tính VAT. Khi đó cần viết lại bất biến cho đúng nghiệp vụ, thay vì coi quy tắc minh họa là chuẩn chung.

Có thể phân biệt ba loại điều kiện:

| Loại điều kiện | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Tiền điều kiện** | Đầu vào thao tác có hợp lệ? | `addLine` nhận số lượng nguyên dương |
| **Bất biến đối tượng** | Sau một thao tác thành công, object có còn nhất quán? | Mọi dòng có số lượng dương; tổng tiền là số nguyên an toàn |
| **Hậu điều kiện** | Thao tác đã cam kết điều gì? | Sau `submit()` thành công, `status === "submitted"` |

Một bất biến có thể đòi hỏi nhiều tiền điều kiện và nhiều lệnh cập nhật phối hợp. Ví dụ sửa số lượng không chỉ kiểm tra `quantity` mới, mà còn phải tính xem `total` mới có tràn miền số nguyên an toàn không.

## 2. Trước: dữ liệu mở và quy tắc nằm ở bên ngoài

Ví dụ TypeScript sau cho phép các thành phần khác ghi trực tiếp vào object:

```ts
type OrderStatus = "draft" | "submitted";

type OrderLine = {
  sku: string;
  unitPrice: number; // VND
  quantity: number;
};

class MutableOrder {
  status: OrderStatus = "draft";
  lines: OrderLine[] = [];
}

function submitOrder(order: MutableOrder): void {
  if (order.status !== "draft") {
    throw new Error("ORDER_NOT_DRAFT");
  }
  if (order.lines.length === 0) {
    throw new Error("EMPTY_ORDER");
  }
  order.status = "submitted";
}

const order = new MutableOrder();
order.lines.push({ sku: "BOOK", unitPrice: 100_000, quantity: 1 });
submitOrder(order);

// Một caller khác vẫn sửa được đơn đã submit:
order.lines[0].quantity = -5;
// Và có thể bỏ qua toàn bộ hàm submitOrder:
order.status = "draft";
```

Hàm `submitOrder` có kiểm tra nhưng **không kiểm soát được tất cả đường ghi**. Controller, handler, job hay test có thể tự sửa `lines` và `status`. Khi chính sách xác thực thay đổi, lập trình viên phải lần theo những nơi gọi getter/setter hoặc truy cập mảng để biết quy tắc còn hiệu lực ở đâu.

| Triệu chứng cần khảo sát | Rủi ro |
| --- | --- |
| Ghi trực tiếp vào `order.lines` từ nhiều nơi | Bỏ qua kiểm tra số lượng, SKU và giới hạn tiền |
| Dùng setter cho `status` tùy ý | Nhảy trạng thái, sửa đơn đã chốt |
| Controller A và job B đều kiểm tra đơn rỗng | Quy tắc bị sao chép; dễ lệch khi nghiệp vụ đổi |
| Hàm bên ngoài liên tục lấy dữ liệu `Order` để quyết định có cho sửa không | Trách nhiệm quyết định trạng thái bị đặt xa dữ liệu |

Đây là dấu hiệu của thiết kế thiếu ranh giới thay đổi, chứ không thể kết luận lỗi chỉ từ việc có trường `public`. Một DTO chỉ dùng để truyền dữ liệu, không nắm giữ bất biến nghiệp vụ, có thể hoàn toàn phù hợp với thuộc tính công khai.

## 3. Sau: chỉ công khai hành động hợp lệ

Ta thiết kế lại API của `Order` theo **ý định nghiệp vụ**: `addLine`, `changeQuantity` và `submit`. Trạng thái lưu bên trong dùng private field `#` của JavaScript; code bên ngoài chỉ nhận snapshot của dòng hàng, không nhận mảng nội bộ. Các phép tính và kiểm tra được đặt trước khi cập nhật nhằm tránh để object ở trạng thái dở dang khi thao tác ném lỗi.

```ts
type OrderStatus = "draft" | "submitted";

type OrderLine = Readonly<{
  sku: string;
  unitPrice: number; // VND, số nguyên
  quantity: number;
}>;

class Order {
  #status: OrderStatus = "draft";
  #lines: OrderLine[] = [];

  get status(): OrderStatus {
    return this.#status;
  }

  get lines(): ReadonlyArray<OrderLine> {
    // Copy cả mảng và từng phần tử: không lộ reference nội bộ.
    return this.#lines.map((line) => ({ ...line }));
  }

  get total(): number {
    return this.#lines.reduce(
      (sum, line) => sum + line.unitPrice * line.quantity,
      0
    );
  }

  addLine(candidate: OrderLine): void {
    this.requireDraft();

    const sku = candidate.sku.trim();
    if (sku.length === 0) {
      throw new Error("INVALID_SKU");
    }
    if (
      !Number.isSafeInteger(candidate.quantity) ||
      candidate.quantity <= 0
    ) {
      throw new Error("INVALID_QUANTITY");
    }
    if (
      !Number.isSafeInteger(candidate.unitPrice) ||
      candidate.unitPrice < 0
    ) {
      throw new Error("INVALID_PRICE");
    }
    if (this.#lines.some((line) => line.sku === sku)) {
      throw new Error("DUPLICATE_SKU");
    }

    const amount = candidate.unitPrice * candidate.quantity;
    if (
      !Number.isSafeInteger(amount) ||
      !Number.isSafeInteger(this.total + amount)
    ) {
      throw new Error("AMOUNT_OVERFLOW");
    }

    // Chỉ cập nhật sau khi tất cả kiểm tra đều thành công.
    this.#lines.push({
      sku,
      unitPrice: candidate.unitPrice,
      quantity: candidate.quantity,
    });
  }

  changeQuantity(sku: string, quantity: number): void {
    this.requireDraft();
    if (!Number.isSafeInteger(quantity) || quantity <= 0) {
      throw new Error("INVALID_QUANTITY");
    }

    const index = this.#lines.findIndex((line) => line.sku === sku);
    if (index < 0) {
      throw new Error("LINE_NOT_FOUND");
    }
    const original = this.#lines[index]!;
    const nextAmount = original.unitPrice * quantity;
    if (!Number.isSafeInteger(nextAmount)) {
      throw new Error("AMOUNT_OVERFLOW");
    }
    const previousAmount = original.unitPrice * original.quantity;
    const nextTotal = this.total - previousAmount + nextAmount;
    if (!Number.isSafeInteger(nextTotal)) {
      throw new Error("AMOUNT_OVERFLOW");
    }

    this.#lines[index] = { ...original, quantity };
  }

  submit(): void {
    this.requireDraft();
    if (this.#lines.length === 0) {
      throw new Error("EMPTY_ORDER");
    }
    this.#status = "submitted";
  }

  private requireDraft(): void {
    if (this.#status !== "draft") {
      throw new Error("ORDER_NOT_DRAFT");
    }
  }
}
```

Ví dụ sử dụng:

```ts
const order = new Order();
order.addLine({ sku: "BOOK", unitPrice: 100_000, quantity: 2 });
order.changeQuantity("BOOK", 3);
order.submit();

console.log(order.total);  // 300000
console.log(order.status); // "submitted"

// order.changeQuantity("BOOK", 4); // Ném ORDER_NOT_DRAFT
// order.status = "draft";          // Lỗi kiểm tra kiểu: chỉ đọc
// order.lines.push(...);           // Lỗi kiểm tra kiểu: mảng readonly
```

**Điểm cốt lõi:** Bên ngoài không quyết định `Order` được sửa ở trạng thái nào. Caller chỉ đề nghị một hành động, và `Order` xác định hành động có hợp lệ không. Một yêu cầu đổi quy tắc “đơn đã submit có được sửa số lượng hay không” vì thế có vị trí xem xét rõ ràng.

## 4. Đọc tác động lên trách nhiệm, phụ thuộc và trạng thái

So sánh theo các **lối thay đổi trạng thái** thay vì chỉ đếm getter, setter hoặc số dòng:

| Tình huống | Trước: `MutableOrder` | Sau: `Order` |
| --- | --- | --- |
| Thêm dòng có số lượng âm | Caller có thể `push` trực tiếp | `addLine` từ chối bằng `INVALID_QUANTITY` |
| Submit đơn rỗng | Hàm `submitOrder` có chặn, nhưng caller khác có thể gán `status` | Chỉ `submit()` thay đổi trạng thái và bắt buộc có dòng |
| Thêm dòng trùng SKU | Mảng công khai không tự bảo vệ | `addLine` kiểm tra SKU đã tồn tại |
| Sửa số lượng sau submit | Có thể sửa phần tử của `lines` | `changeQuantity` gọi `requireDraft` trước khi sửa |
| Vượt giới hạn biểu diễn chính xác của tiền | Có thể phát sinh tổng sai không được nhận biết | `addLine` và `changeQuantity` kiểm tra số tiền và tổng mới |
| Caller giữ tham chiếu đầu vào/đầu ra | Có thể sửa dữ liệu từ ngoài mà object không biết | `Order` lưu bản sao và trả snapshot gồm bản sao từng dòng |
| Kiểm thử quy tắc | Phải khảo sát các caller đang ghi trạng thái | Có API công khai tập trung để thử đầu vào hợp lệ/bất hợp lệ |

Đây là sự thay đổi về **quyền sở hữu quyết định**, không chỉ là cấu trúc file. `Order` chịu trách nhiệm bảo toàn những điều kiện thuộc về chính nó. Controller hoặc service sẽ không cần biết trước khi sửa số lượng phải kiểm tra `status`, rồi kiểm tra số nguyên, rồi tính lại tổng. Chính object thực hiện trọn vẹn thao tác.

### Vì sao chỉ thêm getter/setter chưa đủ?

Đoạn sau vẫn có lỗ hổng dù thuộc tính lưu trữ đã là `private`:

```ts
class WeakOrder {
  private items: OrderLine[] = [];

  getItems(): OrderLine[] {
    return this.items; // Làm lộ chính mảng nội bộ!
  }

  setStatus(status: OrderStatus): void {
    // Caller được phép áp đặt mọi trạng thái.
    this.status = status;
  }

  private status: OrderStatus = "draft";
}
```

Một caller có thể gọi `getItems().push(...)` để bỏ qua bất cứ kiểm tra nào. `setStatus("submitted")` cũng không diễn tả điều kiện submit; nó chỉ đổi giá trị. API nên ưu tiên hành động mang nghĩa nghiệp vụ như `submit`, `changeQuantity`, `cancel` (nếu nghiệp vụ có hủy), kèm các tiền điều kiện thích hợp.

### Sao chép dữ liệu cũng là một phần của đóng gói

`ReadonlyArray` và `Readonly<T>` chỉ ngăn một số phép ghi **ở thời điểm kiểm tra kiểu TypeScript**. Chúng không tự động đóng băng object tại runtime và không bảo vệ khỏi JavaScript thuần, ép kiểu hoặc tham chiếu đã lộ. Vì vậy, ví dụ chủ động copy ở hai chiều:

```ts
const source = { sku: "BOOK", unitPrice: 100_000, quantity: 2 };
const order = new Order();
order.addLine(source);

source.quantity = -9;      // Chỉ làm thay đổi source.
console.log(order.total);  // Vẫn 200000.

const view = order.lines;
// Dòng tiếp theo cố tình ép kiểu để mô phỏng mã JS không có readonly:
(view[0] as { quantity: number }).quantity = -9;
console.log(order.total);  // Vẫn 200000.
```

Với dữ liệu lồng nhau như `options: { ... }` hoặc `address: { ... }`, copy một cấp bằng `{ ...line }` **không đủ**: cần copy sâu có chủ đích, cấu trúc bất biến, hoặc value object thực sự không đổi. Đừng trả về trực tiếp `Map`, `Set`, `Date`, mảng hay object nội bộ có thể đột biến nếu chúng chứa trạng thái phải được bảo vệ.

## 5. Ranh giới nào nên chịu trách nhiệm kiểm tra?

Đóng gói tốt không có nghĩa một entity phải tự làm mọi thứ. Hãy đặt quy tắc ở nơi có đủ thông tin để ra quyết định và nơi mọi đường thay đổi liên quan đều đi qua được.

| Ranh giới | Trách nhiệm phù hợp | Ví dụ |
| --- | --- | --- |
| **API / input boundary** | Kiểm tra hình dạng dữ liệu không tin cậy, kiểu dữ liệu, định dạng và giới hạn request | Chuyển JSON thành `OrderLine` có `sku` là chuỗi |
| **Entity / domain object** | Bảo vệ bất biến của một đối tượng và các chuyển trạng thái nội bộ | Không cho sửa đơn `submitted`; dòng hàng có số lượng dương |
| **Domain service / policy** | Quy tắc liên quan nhiều đối tượng hoặc biến thể chính sách, khó quy về một object | Tính ưu đãi theo thành viên và chiến dịch |
| **Application service** | Điều phối truy cập dữ liệu, xác thực quyền, giao tiếp hệ thống ngoài | Nạp đơn, kiểm tra quyền sửa đơn, gọi `order.submit()`, lưu lại |
| **Database / transaction** | Chống cập nhật đồng thời hoặc ghi vòng qua object, giữ ràng buộc toàn vẹn khi lưu | Unique constraint, version check, atomic update |

Ví dụ, `Order` có thể đảm bảo trạng thái của nó không bị thay đổi trái quy tắc, nhưng **không thể tự chứng minh người gọi đã đăng nhập có quyền sửa đơn của khách hàng khác**. Đó thường là trách nhiệm của application service dựa trên quyền truy cập đã xác thực. Tương tự, một instance `Order` hợp lệ trong bộ nhớ không bảo đảm hai request đồng thời không ghi đè lên nhau trong cơ sở dữ liệu.

Luồng hợp lý cho yêu cầu sửa số lượng:

```text
HTTP/CLI message
    │
    ▼
Parse + validate dữ liệu đầu vào
    │
    ▼
Application service (kiểm tra quyền, nạp đơn)
    │
    ▼
Order.changeQuantity(sku, quantity)
    │  ├─ chỉ cho sửa khi draft
    │  ├─ số lượng nguyên dương
    │  └─ số tiền mới hợp lệ
    ▼
Repository lưu trong transaction + kiểm tra version
    │
    ▼
Trả kết quả / phát sự kiện sau khi lưu thành công
```

Tại ranh giới API, kiểu TypeScript không thay cho kiểm tra runtime đối với payload không tin cậy. Ví dụ `candidate.sku.trim()` trong `Order.addLine` giả định rằng caller đã chuyển payload thành `OrderLine` có `sku` đúng kiểu. Nếu API nhận JSON chứa `sku: null` rồi ép kiểu để gọi thẳng entity, có thể ném lỗi kiểu JavaScript thay vì lỗi nghiệp vụ. Cần parse và kiểm tra dạng dữ liệu trước; entity vẫn bảo vệ các bất biến cần thiết ngay cả khi caller không biết chính sách giá hoặc vòng đời đơn.

**Bất biến trong bộ nhớ và tính nhất quán khi lưu là hai vấn đề khác nhau.** Nếu hai tiến trình cùng đọc đơn ở phiên bản `v=3`, cùng sửa rồi lưu, một tiến trình có thể ghi đè kết quả của tiến trình kia. Có thể dùng optimistic locking (cập nhật `WHERE id=? AND version=3` và tăng version), transaction hoặc cơ chế tương đương. Nếu hệ thống có nhiều lối ghi DB, ràng buộc DB cần hỗ trợ bảo vệ dữ liệu khi object không được gọi. Với đơn đã lưu từ phiên bản cũ, đường tái tạo object từ database cũng phải kiểm tra hoặc chủ động xử lý trạng thái dữ liệu cũ không hợp lệ.

## 6. Kiểm chứng bằng test: bất biến phải đúng trên mọi đường công khai

Ví dụ test dưới đây dùng Vitest và lớp `Order` ở phần 3. Test tập trung vào **trạng thái sau thao tác**, bao gồm trường hợp thao tác thất bại mà object vẫn phải giữ nguyên dữ liệu cũ.

```ts
import { describe, expect, it } from "vitest";

describe("Order invariants", () => {
  it("không submit được đơn rỗng", () => {
    const order = new Order();

    expect(() => order.submit()).toThrow("EMPTY_ORDER");
    expect(order.status).toBe("draft");
    expect(order.lines).toEqual([]);
  });

  it("từ chối dòng sai và không làm thay đổi trạng thái", () => {
    const order = new Order();
    expect(() =>
      order.addLine({ sku: "A", unitPrice: 100_000, quantity: -1 })
    ).toThrow("INVALID_QUANTITY");

    expect(order.total).toBe(0);
    expect(order.lines).toHaveLength(0);
  });

  it("chuẩn hóa SKU và từ chối SKU trùng", () => {
    const order = new Order();
    order.addLine({ sku: " A ", unitPrice: 100, quantity: 2 });

    expect(() =>
      order.addLine({ sku: "A", unitPrice: 100, quantity: 1 })
    ).toThrow("DUPLICATE_SKU");
    expect(order.lines).toHaveLength(1);
    expect(order.lines[0]!.sku).toBe("A");
    expect(order.total).toBe(200);
  });

  it("không cho sửa hoặc submit thêm lần nữa sau khi chốt", () => {
    const order = new Order();
    order.addLine({ sku: "A", unitPrice: 100, quantity: 2 });
    order.submit();

    expect(() => order.changeQuantity("A", 3))
      .toThrow("ORDER_NOT_DRAFT");
    expect(() => order.addLine({
      sku: "B", unitPrice: 100, quantity: 1,
    })).toThrow("ORDER_NOT_DRAFT");
    expect(() => order.submit()).toThrow("ORDER_NOT_DRAFT");
    expect(order.total).toBe(200);
    expect(order.status).toBe("submitted");
  });

  it("không cập nhật khi tổng mới vượt miền số nguyên an toàn", () => {
    const order = new Order();
    order.addLine({
      sku: "A",
      unitPrice: Number.MAX_SAFE_INTEGER,
      quantity: 1,
    });

    expect(() => order.changeQuantity("A", 2))
      .toThrow("AMOUNT_OVERFLOW");
    expect(order.lines[0]!.quantity).toBe(1);
    expect(order.total).toBe(Number.MAX_SAFE_INTEGER);
  });

  it("không bị sửa trạng thái qua tham chiếu ngoài", () => {
    const order = new Order();
    const input = { sku: "A", unitPrice: 10, quantity: 2 };
    order.addLine(input);

    input.quantity = 999;
    (order.lines[0]! as { quantity: number }).quantity = 999;

    expect(order.lines[0]!.quantity).toBe(2);
    expect(order.total).toBe(20);
  });
});
```

Với hệ thống thực, thêm test các chuyển trạng thái được phép, khôi phục dữ liệu từ kho lưu trữ, caller dùng JavaScript hoặc dữ liệu không tin cậy, cập nhật đồng thời và ranh giới transaction. Nếu đơn có số lượng dòng lớn, hãy đo chi phí của việc tính lại `total` và tìm SKU bằng mảng trước khi tối ưu sang cấu trúc chỉ mục; code minh họa ưu tiên sự rõ ràng của bất biến.

## 7. Nhận diện code smell và chọn mức đóng gói phù hợp

Không nên kết luận “cần refactor” chỉ vì thấy một class có field công khai. Hãy tìm **bằng chứng một quy tắc cần bảo vệ nhưng đang bị phân tán hoặc dễ bỏ qua**:

| Dấu hiệu quan sát | Câu hỏi cần xác minh | Hướng thay đổi có thể cân nhắc |
| --- | --- | --- |
| Nhiều chỗ kiểm tra `status === "draft"` rồi mới sửa dữ liệu | Có lối sửa nào quên kiểm tra không? Quy tắc có thật sự giống nhau? | Đưa thao tác sửa và điều kiện vào entity |
| Các controller thao tác trực tiếp với `order.lines` | Caller có thể tạo số lượng âm, SKU trùng hoặc tổng tiền sai không? | Giữ bộ sưu tập private, công khai hành động có tên rõ |
| Quy tắc đổi thì phải sửa nhiều caller | Những nơi đó cùng một trách nhiệm hay cố ý khác nhau? | Tập trung bất biến chung; giữ chính sách khác biệt ở đúng ranh giới |
| Test phải dựng database chỉ để thử điều kiện submit | Kiểm tra trạng thái có thực sự cần I/O không? | Kiểm thử entity độc lập; đẩy lưu trữ sang application service |
| Lớp `Order` ngày càng biết nhiều SDK, email, payment | Đang kéo thêm trách nhiệm không thuộc trạng thái đơn? | Giữ entity quản lý bất biến; để I/O ở service/adapter |

Sau khi khoanh vùng, có thể ghi lại số lối ghi trực tiếp vào trạng thái, số bản sao của cùng một kiểm tra, lịch sử lỗi do trạng thái bất hợp lệ, số module phải sửa khi thay đổi một quy tắc và độ khó khi viết test. Những chỉ số này **hỗ trợ ưu tiên**; chúng không tự động chứng minh mọi public field là code smell hoặc mọi lớp cần thêm interface.

### Không phải dữ liệu nào cũng cần một entity hành vi

- **DTO, API response, event payload:** mục tiêu chính là vận chuyển dữ liệu; type, schema validation và cấu trúc bất biến thường phù hợp hơn một lớp chứa hàng loạt phương thức.
- **Value object:** nhiều giá trị như `Money`, `EmailAddress` hoặc `DateRange` có thể được tạo qua factory kiểm tra hợp lệ rồi bất biến suốt vòng đời. Khi đó không cần setter hay phương thức sửa nội bộ.
- **Entity có vòng đời:** `Order` có các thao tác chuyển trạng thái nên việc đặt quy tắc trong cùng đối tượng giúp tập trung quyền thay đổi.
- **Quy tắc phụ thuộc hệ thống ngoài hoặc nhiều aggregate:** cần cân nhắc domain service, application service và transaction, không nhồi mọi thao tác vào một “God Object”.

Trong ví dụ trên, việc dùng số nguyên an toàn là để tránh lỗi biểu diễn trong bài học. Với bài toán tiền tệ nhiều loại tiền, tỷ giá, thuế hoặc số thập phân, nên cân nhắc một `Money` value object dùng minor unit/decimal phù hợp và quy tắc làm tròn được xác định rõ. Việc tạo trừu tượng đó cần xuất phát từ yêu cầu thực tế.

### Refactoring và thay đổi nghiệp vụ phải được phân biệt

Giả sử mã cũ **đã cho phép** submit đơn rỗng và dữ liệu này có trong database. Phiên bản mới từ chối đơn rỗng sẽ tạo một **thay đổi hành vi có chủ ý**, không còn là thao tác refactoring thuần túy giữ nguyên hành vi. Trước khi bật quy tắc mới cần kiểm tra dữ liệu hiện có, viết characterization test cho hành vi cũ, xác nhận yêu cầu với người sở hữu nghiệp vụ, chuẩn bị kế hoạch xử lý dữ liệu cũ và kiểm thử luồng tương thích.

Tương tự, nếu nhiều thành phần đang sửa mảng `lines` trực tiếp, thay chúng bằng `addLine` và `changeQuantity` cần khảo sát từng caller. Có thể họ đang dựa vào cơ chế thay thế dòng, xóa dòng hoặc gộp SKU mà API mới chưa mô tả. Một ranh giới đóng gói tốt phải thể hiện **đủ các hành động nghiệp vụ hợp lệ**, không chỉ khóa field rồi buộc caller tìm cách lách.

## 8. Bài tập đọc và thảo luận

**Tình huống A.** Một job đồng bộ dữ liệu mỗi đêm gọi `order.lines.push(...)`. Sau khi đã đưa `lines` về private, job không biên dịch. Nên mở lại getter ghi hay bổ sung hành động?

Gợi ý: xác định mục đích thực sự của job. Nếu đây là bổ sung dòng khi đơn còn `draft`, dùng `addLine`. Nếu job cần hiệu chỉnh đơn `submitted` để xử lý sai lệch vận hành, đây là một *use case khác* cần quy tắc, quyền và lịch sử thay đổi riêng. Không nên lách bằng cách trả lại mảng có thể sửa.

**Tình huống B.** Hai request đồng thời cùng đọc đơn `draft`, mỗi request thêm một SKU khác nhau, rồi cùng lưu. Mỗi object tạm thời đều thỏa mọi bất biến. Vì sao có thể vẫn mất dữ liệu?

Gợi ý: bất biến trong từng object không ngăn *lost update* ở ranh giới lưu trữ. Cần cơ chế đồng bộ/kiểm tra version hoặc transaction theo đặc tính lưu trữ.

**Tình huống C.** Một DTO `OrderResponse` có toàn bộ field `public readonly` và không có phương thức nghiệp vụ. Có nhất thiết phải tạo `OrderResponseService` hoặc biến nó thành domain entity không?

Gợi ý: không. Nếu DTO chỉ mang snapshot ra API, cách thiết kế đơn giản này có thể đúng mục đích. Hãy hỏi đối tượng có sở hữu bất biến và vòng đời cần bảo vệ hay không.

**Tình huống D.** Đội ngũ đề xuất thay `changeQuantity` bằng `setLines` để linh hoạt. Điều gì có thể mất đi?

Gợi ý: `setLines` mở rộng bề mặt thay đổi; caller có thể phải tự hiểu SKU trùng, tổng tiền, trạng thái và quy tắc cập nhật. Nếu nghiệp vụ thật sự cần thay toàn bộ giỏ, hãy định nghĩa hành động `replaceLines` với điều kiện và hậu điều kiện rõ ràng, kiểm tra toàn bộ dữ liệu mới trước khi thay.

## 9. Checklist khi review

1. Đã ghi rõ các trạng thái hợp lệ và chuyển trạng thái được phép chưa?
2. Mọi đường tạo hoặc sửa dữ liệu (constructor, factory, method, deserialize, job, migration) có giữ các bất biến cần thiết không?
3. Getter, collection và nested object có làm lộ tham chiếu nội bộ có thể sửa không?
4. Khi thao tác thất bại, trạng thái cũ có được giữ nguyên không?
5. Quy tắc trong entity có thuộc trách nhiệm của chính entity, hay thực ra thuộc quyền truy cập, giao dịch hoặc chính sách bên ngoài?
6. Đã có test cho đường hợp lệ, đường bị từ chối, trạng thái biên và dữ liệu lịch sử chưa?
7. Lợi ích bảo trì có phù hợp với mức trừu tượng, chi phí di chuyển caller và dữ liệu đang tồn tại không?

**Kết luận:** Đóng gói dữ liệu cùng quy tắc không nhằm giấu càng nhiều field càng tốt. Nó nhằm tạo một ranh giới nơi **trạng thái chỉ được thay đổi bằng hành động hợp lệ**, điều kiện có thể được kiểm thử tại chỗ và các thay đổi nghiệp vụ ít lan sang những phần không liên quan. Khi thấy mùi mã liên quan đến trách nhiệm hoặc khả năng bảo trì, hãy dùng ngữ cảnh, test và bằng chứng thay đổi để chọn mức refactoring vừa đủ.
