# Sử dụng dữ liệu bất biến và bản sao phòng vệ khi phù hợp

Một hàm có thể cho kết quả đúng ở lần chạy đầu tiên nhưng sai ở lần thứ hai chỉ vì một đối tượng khác đã sửa mảng mà nó đang giữ tham chiếu. Một phép sắp xếp danh sách để hiển thị có thể vô tình đảo thứ tự dữ liệu trong cache. Một getter trả về ngày đặt hàng có thể cho caller thay đổi ngày đó bằng `setTime()`, dù class không hề có setter. Đây đều là những dấu hiệu thường gặp của **Mutable Data** (*dữ liệu khả biến*): trạng thái được thay đổi qua nhiều đường khiến người đọc khó xác định **ai sở hữu dữ liệu, lúc nào dữ liệu đổi và bất biến nào còn đúng**.

Bài học thuộc chương **Dữ liệu khả biến** trong module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện các code smell như **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn refactoring phù hợp thay vì sửa máy móc. Ở bài này, ta tập trung vào hai kỹ thuật:

- **Dữ liệu bất biến (immutable data):** thay vì sửa trực tiếp một giá trị đã được chia sẻ, biểu diễn cập nhật bằng việc tạo giá trị mới theo hợp đồng rõ.
- **Bản sao phòng vệ (defensive copy):** sao chép dữ liệu tại ranh giới nhận hoặc trả dữ liệu để một bên không thể vô tình sửa trạng thái mà bên kia đang sở hữu.

Mục tiêu **không phải cấm mọi mutation**. Mutation cục bộ, không chia sẻ, thường đơn giản và hiệu quả. Cần dùng bất biến và bản sao ở nơi chúng **giảm nguy cơ aliasing, bảo vệ bất biến nghiệp vụ và làm trách nhiệm thay đổi rõ hơn**.

## 1. Hiểu vấn đề gốc: mutation, aliasing và quyền sở hữu

**Mutation** là thay đổi trạng thái của một đối tượng đã tồn tại, chẳng hạn gán thuộc tính, sửa phần tử mảng, `push`, `sort`, `Date.setTime` hoặc thay nội dung một `Map`.

**Aliasing** là hiện tượng nhiều biến hoặc thành phần giữ tham chiếu tới **cùng một đối tượng**. Khi một bên sửa đối tượng, bên còn lại quan sát thấy thay đổi mà không được thông báo trực tiếp.

~~~ts
const lines = [
  { sku: "A", unitPriceCents: 1_000, quantity: 1 },
];

const previewLines = lines; // Không tạo bản sao.
previewLines[0].quantity = 8;

console.log(lines[0].quantity); // 8
~~~

`previewLines` và `lines` là hai biến nhưng trỏ đến cùng một mảng và cùng phần tử bên trong. Một lệnh gán trong phần hiển thị đã làm thay đổi dữ liệu dùng để tính tiền.

### 1.1. Khi nào đây trở thành code smell?

Hãy xem một tình huống đổi quy tắc hoặc sửa lỗi:

> "Checkout đôi khi tính tiền bằng số lượng mới, trong khi dữ liệu giỏ hàng được nạp trước đó vẫn đúng. Không rõ chỗ nào đã thay số lượng."

Nếu nhiều lớp có thể sửa `cart.lines`, ta phải lần theo controller, UI, cache, bộ tính giá và event handler để tìm người đã mutate. Chỉ một biến dùng chung khiến **đường đọc** và **đường ghi** trở nên gắn chặt.

| Quan sát | Rủi ro có thể xảy ra | Điều cần kiểm chứng |
| --- | --- | --- |
| Nhiều module giữ cùng một tham chiếu mutable | Một module sửa làm module khác thấy kết quả bất ngờ | Ai tạo, giữ và được phép cập nhật object? |
| Public getter trả mảng/đối tượng nội bộ | Caller có thể đi vòng qua validation | Có bất biến cần bảo vệ khi sửa dữ liệu không? |
| `sort()`, `reverse()`, `splice()` trên mảng nhận vào | Hàm gây tác dụng phụ không được công bố | Caller có kỳ vọng đầu vào không đổi không? |
| Dữ liệu được thay đổi sau khi truyền cho tác vụ async | Xử lý bằng snapshot không nhất quán với lúc bắt đầu | Có cần một phiên bản trạng thái cố định cho mỗi yêu cầu? |
| Cache lưu object mutable và trả nguyên tham chiếu | Consumer vô tình sửa kết quả cache dùng chung | Chính sách sở hữu và invalidation là gì? |
| Cùng một cờ/trường bị sửa từ nhiều nơi | Bất biến và chuyển trạng thái không được kiểm soát | Có nên đóng gói thao tác thay đổi vào domain object không? |

Một mutation đơn giản trong vòng lặp với biến cục bộ **không phải smell chỉ vì có phép gán**. Vấn đề là **trạng thái chung khó dự đoán**, không phải sự xuất hiện của từ khóa `let`.

### 1.2. Bất biến nội tại và bất biến giữa các thành phần

Ví dụ với giỏ hàng:

- `quantity` phải là số nguyên dương đối với mỗi dòng đã chọn.
- `unitPriceCents` phải là số nguyên không âm.
- Một phiên bản giỏ hàng có cùng dữ liệu phải cho cùng tổng tiền theo cùng chính sách giá.
- Việc tạo bản xem trước không được tự ý thay đổi giỏ hàng gốc.

Nếu caller có thể gán `cart.lines[0].quantity = -5`, kiểm tra trong constructor trở nên vô nghĩa vì dữ liệu **có thể bị phá sau khi đã xác thực**. Cần quyết định nơi bảo vệ bất biến: domain object, một module hàm thuần có hợp đồng rõ, hay một tầng quản lý trạng thái có kiểm soát.

## 2. Phân biệt bốn cách giữ và truyền dữ liệu

| Cách làm | Ví dụ | Khả năng chia sẻ mutation | Phù hợp khi |
| --- | --- | --- | --- |
| **Truyền tham chiếu mutable** | `service.run(lines)` rồi service giữ trực tiếp `lines` | Có, nếu một bên sửa | Có hợp đồng sở hữu rõ, phạm vi ngắn và mutation được mong đợi |
| **Bản sao nông (shallow copy)** | `const copy = [...lines]` | Mảng mới, **phần tử object vẫn chung** | Phần tử bất biến hoặc chỉ cần thay đổi cấu trúc mảng |
| **Bản sao sâu hoặc sao chép có chọn lọc** | `lines.map(line => ({ ...line }))` cho dữ liệu phẳng | Không chia sẻ phần tử đã được sao chép; dữ liệu lồng sâu cần xử lý tiếp | Ranh giới cần tách quyền sửa dữ liệu |
| **Giá trị bất biến và cập nhật tạo giá trị mới** | `nextCart = cart.withQuantity("A", 2)` | Caller không được mutate trạng thái cũ qua API hợp lệ | Cần snapshot ổn định, undo hoặc quy tắc thay đổi tập trung |

Phân biệt ba khái niệm:

1. **Read-only ở mức kiểu:** compiler ngăn gán qua một tham chiếu được khai báo `readonly`.
2. **Bất biến tại runtime:** object không thể bị sửa qua các đường sử dụng hợp lệ của runtime và mô hình dữ liệu.
3. **Quyền sở hữu độc lập:** không có tham chiếu mutable bên ngoài nào có thể thay đổi dữ liệu mà thành phần đang coi là của mình.

Chúng có liên quan nhưng không đồng nhất. Một object được đánh dấu `readonly` có thể vẫn bị đổi từ alias mutable. Một mảng mới sau shallow copy có thể vẫn chia sẻ các object bên trong.

## 3. Những ngộ nhận TypeScript/JavaScript thường gặp

### 3.1. `readonly` không tạo bản sao và không khóa runtime

~~~ts
type Line = {
  sku: string;
  unitPriceCents: number;
  quantity: number;
};

const original: Line[] = [
  { sku: "A", unitPriceCents: 500, quantity: 1 },
];

const view: readonly Line[] = original;
original[0].quantity = 9;

console.log(view[0].quantity); // 9
~~~

`readonly Line[]` ngăn các thao tác thay đổi **cấu trúc mảng qua biến `view`** ở thời điểm kiểm tra kiểu; nó không khóa các object `Line` bên trong, và `original` vẫn là alias có quyền sửa. Cũng không nên tin rằng ép kiểu `as readonly Line[]` có thể bảo vệ dữ liệu nhận từ JSON.

Ngay cả với `Readonly<Line>`, TypeScript vẫn chủ yếu bảo vệ tại **compile time**. JavaScript runtime, dữ liệu bên ngoài và ép kiểu có thể vượt qua ràng buộc kiểu.

### 3.2. Spread copy là bản sao nông

~~~ts
const original = [
  { sku: "A", quantity: 1 },
];
const shallow = [...original];

shallow.push({ sku: "B", quantity: 2 });
console.log(original.length); // 1: cấu trúc mảng tách biệt.

shallow[0].quantity = 99;
console.log(original[0].quantity); // 99: phần tử vẫn được chia sẻ.
~~~

Để tạo bản sao độc lập cho **các dòng dữ liệu phẳng** trên, ta có thể viết:

~~~ts
const copied = original.map((line) => ({ ...line }));
copied[0].quantity = 3;
console.log(original[0].quantity); // 99, không đổi theo copied.
~~~

Nếu `line` chứa `metadata`, `options` hoặc object lồng nhau, `{ ...line }` vẫn là **bản sao nông cho từng dòng**. Phải xác định độ sâu cần bảo vệ dựa trên hợp đồng và cấu trúc dữ liệu.

### 3.3. `Object.freeze` chỉ đóng băng nông

~~~ts
const config = Object.freeze({
  rates: { vip: 0.1 },
});

config.rates.vip = 0.2; // Object lồng nhau vẫn mutable.
~~~

`Object.freeze(config)` khóa các thuộc tính **trực tiếp** của `config`, không đệ quy đóng băng `rates`. Một hàm `deepFreeze` tự viết cần xử lý tham chiếu vòng, array, đối tượng đặc biệt, `Map`/`Set`, proxy và các tình huống runtime khác; không nên tự động áp dụng cho mọi đối tượng.

**Lưu ý quan trọng:** `Object.freeze(new Date(...))` không nhất thiết ngăn `setTime()` thay đổi trạng thái thời gian bên trong `Date`. Việc freeze một `Map` cũng không tự ngăn `map.set()` thay đổi các entry nội bộ. Với các kiểu có trạng thái mutable đặc biệt, cần dùng **giá trị primitive, wrapper, bản sao hoặc API chỉ đọc được kiểm soát**.

### 3.4. `const` không có nghĩa nội dung bất biến

~~~ts
const order = {
  lines: [{ quantity: 1 }],
};
order.lines[0].quantity = 10; // Hợp lệ.
~~~

`const` ngăn gán lại **biến `order`**, không ngăn sửa thuộc tính của object. Đây là khác biệt căn bản giữa **binding không thể gán lại** và **giá trị không bị thay đổi**.

## 4. Ví dụ trước refactoring: giỏ hàng bị thay đổi từ ngoài ý muốn

Giả sử ứng dụng có một giỏ hàng để hiển thị và tính tổng. Dữ liệu đầu vào là các dòng có `sku`, đơn giá bằng cent và số lượng. Mã ban đầu giữ nguyên tham chiếu truyền vào rồi trả lại tham chiếu ấy:

~~~ts
// cart-before.ts
export type CartLine = {
  sku: string;
  unitPriceCents: number;
  quantity: number;
};

export class ShoppingCart {
  constructor(
    private readonly lines: CartLine[]
  ) {}

  getLines(): CartLine[] {
    return this.lines;
  }

  totalCents(): number {
    return this.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity,
      0
    );
  }
}
~~~

Hai đường mutation không cần gọi một phương thức thay đổi giỏ hàng:

~~~ts
import { ShoppingCart } from "./cart-before";

const incomingLines = [
  { sku: "A", unitPriceCents: 1_000, quantity: 1 },
];
const cart = new ShoppingCart(incomingLines);

incomingLines[0].quantity = 5; // Mutation qua đầu vào cũ.
console.log(cart.totalCents()); // 5_000.

const displayedLines = cart.getLines();
displayedLines[0].quantity = -2; // Mutation qua getter.
console.log(cart.totalCents()); // -2_000.
~~~

Mã vẫn chạy, nhưng tổng âm và quyền sửa trạng thái từ bên ngoài có thể vi phạm bất biến nghiệp vụ. Nếu `ShoppingCart` đã kiểm tra số lượng dương trong constructor, việc sửa sau đó vẫn có thể phá điều kiện. Đây là một ví dụ rõ về **Data Class/Mutable Data và encapsulation không hoàn chỉnh**, không đơn giản là "cần đổi `let` thành `const`".

### 4.1. Truy tìm tác nhân sửa dữ liệu

Khi debug, cần xác định:

- Mảng được tạo ở đâu, ai giữ cùng tham chiếu?
- `getLines()` trả bản sao hay trả thẳng internal state?
- Có consumer nào dùng `sort`, `splice`, `push` hoặc gán thuộc tính phần tử?
- Có tác vụ async nào giữ tham chiếu và dùng nó sau khi UI đã cập nhật?
- Bất biến nào đã được xác nhận ở đầu vào và có còn đúng khi sử dụng?

Mỗi câu hỏi giúp phân biệt **lỗi ownership/aliasing** với **lỗi công thức tính tiền**. Chỉ sửa hàm `totalCents()` để ép kết quả về 0 có thể che lỗi dữ liệu âm chứ không giải quyết nguyên nhân.

## 5. Sau refactoring: phòng vệ tại hai chiều của ranh giới

Ta xác định hợp đồng của ví dụ:

- Một giỏ hàng là **snapshot bất biến về mặt sử dụng**: tạo ra rồi thì không bị sửa thông qua API công khai.
- Để thay số lượng, caller gọi `withQuantity`; hàm trả **một `ShoppingCart` mới**.
- SKU phải là chuỗi không rỗng, không trùng trong cùng giỏ; số lượng phải là số nguyên dương, đơn giá là số nguyên không âm.
- Tổng tiền (cent) và thành tiền từng dòng phải nằm trong phạm vi số nguyên an toàn của JavaScript.
- `snapshot()` trả **bản sao** để UI hoặc serializer có thể dùng mà không sửa state của giỏ.

### 5.1. Code TypeScript minh họa đầy đủ

~~~ts
// shopping-cart.ts
export type CartLine = {
  sku: string;
  unitPriceCents: number;
  quantity: number;
};

export type CartSnapshot = {
  cartId: string;
  lines: CartLine[];
};

export class ShoppingCart {
  private constructor(
    private readonly cartId: string,
    private readonly lines: readonly Readonly<CartLine>[]
  ) {}

  static create(
    cartId: string,
    inputLines: readonly Readonly<CartLine>[]
  ): ShoppingCart {
    if (typeof cartId !== "string" || !cartId.trim()) {
      throw new Error("Cart id is required");
    }
    if (!Array.isArray(inputLines)) {
      throw new Error("Cart lines must be an array");
    }

    const seenSku = new Set<string>();
    let subtotalCents = 0;
    const copiedLines = inputLines.map((line) => {
      if (
        !line || typeof line.sku !== "string" ||
        !line.sku.trim() || seenSku.has(line.sku)
      ) {
        throw new Error("Missing or duplicate SKU");
      }
      if (
        !Number.isSafeInteger(line.unitPriceCents) ||
        line.unitPriceCents < 0 ||
        !Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0
      ) {
        throw new Error("Invalid price or quantity");
      }

      const lineTotal = line.unitPriceCents * line.quantity;
      if (!Number.isSafeInteger(lineTotal)) {
        throw new Error("Line total exceeds safe integer range");
      }
      subtotalCents += lineTotal;
      if (!Number.isSafeInteger(subtotalCents)) {
        throw new Error("Cart total exceeds safe integer range");
      }

      seenSku.add(line.sku);
      // Sao chép từng dòng: không giữ alias từ caller.
      return Object.freeze({
        sku: line.sku,
        unitPriceCents: line.unitPriceCents,
        quantity: line.quantity,
      });
    });

    // Mảng sao chép và từng dòng đều bị freeze.
    return new ShoppingCart(
      cartId,
      Object.freeze(copiedLines)
    );
  }

  totalCents(): number {
    return this.lines.reduce(
      (sum, line) => sum + line.unitPriceCents * line.quantity,
      0
    );
  }

  withQuantity(sku: string, newQuantity: number): ShoppingCart {
    if (!Number.isSafeInteger(newQuantity) || newQuantity <= 0) {
      throw new Error("Quantity must be a positive integer");
    }

    let found = false;
    const updated = this.lines.map((line) => {
      if (line.sku !== sku) return line;
      found = true;
      return { ...line, quantity: newQuantity };
    });
    if (!found) throw new Error("SKU not found");
    return ShoppingCart.create(this.cartId, updated);
  }

  snapshot(): CartSnapshot {
    return {
      cartId: this.cartId,
      // Tạo cả mảng và object dòng mới ở chiều trả dữ liệu.
      lines: this.lines.map((line) => ({ ...line })),
    };
  }
}
~~~

Đây là một mô hình **giỏ hàng đơn giản với các dòng phẳng**, nên sao chép mảng và từng dòng là đủ. Nếu mỗi dòng chứa metadata, cấu hình hoặc option object lồng sâu, phải mở rộng bản sao hoặc dùng những value object bất biến tương ứng. Không thể suy rằng `{ ...line }` bảo vệ mọi cấu trúc dữ liệu.

### 5.2. Bảo vệ chiều nhận và chiều trả dữ liệu

~~~mermaid
flowchart LR
    A["Caller: mảng input mutable"] -->|"create + validate + copy"| B["ShoppingCart: state riêng"]
    B -->|"snapshot + copy"| C["UI/serializer: bản sao mutable"]
    B -->|"withQuantity tạo mới"| D["ShoppingCart phiên bản tiếp theo"]
    A -. "không sửa được B qua alias cũ" .-> B
    C -. "không sửa được B qua snapshot" .-> B
~~~

Nếu chỉ sao chép **đầu vào**, người gọi vẫn có thể sửa state qua getter trả mảng nội bộ. Nếu chỉ sao chép **đầu ra**, alias từ constructor vẫn có thể sửa state sau khi kiểm tra. Cần bảo vệ **cả hai hướng** ở những ranh giới mà quyền sở hữu phải độc lập.

### 5.3. Cách sử dụng: cập nhật bằng giá trị mới

~~~ts
import { ShoppingCart } from "./shopping-cart";

const rawLines = [
  { sku: "A", unitPriceCents: 1_000, quantity: 1 },
];

const version1 = ShoppingCart.create("cart-1", rawLines);
const version2 = version1.withQuantity("A", 3);

console.log(version1.totalCents()); // 1_000.
console.log(version2.totalCents()); // 3_000.

rawLines[0].quantity = 999; // Không làm đổi hai giỏ.
const editableSnapshot = version2.snapshot();
editableSnapshot.lines[0].quantity = 20;

console.log(version1.totalCents()); // Vẫn 1_000.
console.log(version2.totalCents()); // Vẫn 3_000.
~~~

`withQuantity` thể hiện **ý định thay đổi**. Khi muốn so sánh trước/sau hoặc hỗ trợ undo, ta vẫn giữ được `version1`. Không cần tạo cơ chế event sourcing hoặc persistent collection phức tạp chỉ để đạt lợi ích này trong một giỏ nhỏ.

### 5.4. Giới hạn quan trọng của ví dụ

- `private` và `readonly` của TypeScript giúp giới hạn API ở compile time. Nếu cần che trạng thái mạnh hơn ở runtime, có thể dùng trường `#private`, nhưng vẫn phải kiểm tra dữ liệu từ các nguồn không đáng tin.
- `Object.freeze` trong ví dụ có tác dụng vì mỗi dòng chỉ chứa **string và number**. Không áp dụng kết luận tương tự cho `Date`, `Map`, `Set` hoặc object chứa tham chiếu mutable lồng sâu.
- `snapshot()` cố ý tạo **bản sao có thể sửa** để UI thao tác cục bộ. Điều đó không làm thay đổi `ShoppingCart`.
- `ShoppingCart.create` tái xác thực toàn bộ dữ liệu mỗi khi `withQuantity` tạo phiên bản mới. Với giỏ lớn, cần cân nhắc chi phí O(n) và có thể thiết kế cấu trúc chia sẻ trạng thái bất biến hiệu quả hơn.
- Ví dụ chưa xử lý thay đổi giá theo thời gian, giữ chỗ tồn kho, thuế, nhiều loại tiền, giao dịch đồng thời hay snapshot hóa đơn đã phát hành. Những quy tắc này cần có chủ sở hữu và test riêng.

## 6. Viết test để chứng minh không còn aliasing ngoài ý muốn

Chỉ test rằng `totalCents()` trả đúng một lần **chưa chứng minh tính an toàn**. Cần thử thay đổi input sau khi tạo, thay đổi output sau khi đọc, và kiểm tra giá trị cũ không đổi khi tạo phiên bản mới.

Ví dụ Vitest (giả sử code ở mục 5 nằm trong `shopping-cart.ts`):

~~~ts
import { describe, expect, it } from "vitest";
import { ShoppingCart } from "./shopping-cart";

describe("ShoppingCart: bất biến và bản sao phòng vệ", () => {
  it("không bị ảnh hưởng khi caller sửa input sau khi tạo", () => {
    const incoming = [
      { sku: "A", unitPriceCents: 600, quantity: 2 },
    ];
    const cart = ShoppingCart.create("c-1", incoming);

    incoming[0].quantity = 500;
    incoming.push({
      sku: "B", unitPriceCents: 5_000, quantity: 1,
    });

    expect(cart.totalCents()).toBe(1_200);
    expect(cart.snapshot().lines).toHaveLength(1);
  });

  it("không bị ảnh hưởng khi caller sửa snapshot", () => {
    const cart = ShoppingCart.create("c-2", [
      { sku: "A", unitPriceCents: 1_000, quantity: 1 },
    ]);

    const exposed = cart.snapshot();
    exposed.lines[0].quantity = -4;
    exposed.lines.push({
      sku: "B", unitPriceCents: 800, quantity: 2,
    });

    expect(cart.totalCents()).toBe(1_000);
    expect(cart.snapshot().lines).toEqual([
      { sku: "A", unitPriceCents: 1_000, quantity: 1 },
    ]);
  });

  it("withQuantity không sửa phiên bản cũ", () => {
    const before = ShoppingCart.create("c-3", [
      { sku: "A", unitPriceCents: 500, quantity: 1 },
    ]);
    const after = before.withQuantity("A", 4);

    expect(before.totalCents()).toBe(500);
    expect(after.totalCents()).toBe(2_000);
    expect(before.snapshot().lines[0].quantity).toBe(1);
    expect(after.snapshot().lines[0].quantity).toBe(4);
  });

  it("từ chối số lượng sai và không sửa trạng thái", () => {
    const cart = ShoppingCart.create("c-4", [
      { sku: "A", unitPriceCents: 100, quantity: 1 },
    ]);
    expect(() => cart.withQuantity("A", 0))
      .toThrow("Quantity must be a positive integer");
    expect(() => cart.withQuantity("missing", 2))
      .toThrow("SKU not found");
    expect(cart.totalCents()).toBe(100);
  });

  it("không chấp nhận SKU lặp hoặc tổng tràn miền số an toàn", () => {
    expect(() => ShoppingCart.create("c-5", [
      { sku: "A", unitPriceCents: 100, quantity: 1 },
      { sku: "A", unitPriceCents: 200, quantity: 1 },
    ])).toThrow("Missing or duplicate SKU");

    expect(() => ShoppingCart.create("c-6", [
      { sku: "A", unitPriceCents: Number.MAX_SAFE_INTEGER, quantity: 2 },
    ])).toThrow("Line total exceeds safe integer range");
  });
});
~~~

Đây là các test **hợp đồng minh họa** cho cách sử dụng `ShoppingCart`. Với code đang tồn tại và có caller phụ thuộc vào mutation trực tiếp, trước khi refactor nên bổ sung **characterization tests** để biết hành vi cũ và lập kế hoạch di chuyển. Đổi từ mutable sang immutable có thể là thay đổi API thật sự, không phải luôn là refactoring tương thích tuyệt đối.

### 6.1. Test mutation ở đúng điểm ranh giới

Một test có giá trị hơn test chỉ nhìn kiểu `readonly` là:

1. Tạo đối tượng từ input mutable.
2. Sửa input gốc.
3. Kiểm tra đối tượng vẫn giữ dữ liệu đã tạo.
4. Lấy snapshot và sửa snapshot.
5. Kiểm tra đối tượng vẫn không đổi.
6. Tạo phiên bản mới qua API có tên rõ.
7. Kiểm tra cả phiên bản cũ và mới đúng, không chia sẻ mutation ngoài ý muốn.

Nếu dữ liệu có tham chiếu lồng sâu, phải thử mutate **từng loại cấu trúc lồng** đáng quan tâm: mảng con, record, Date hoặc Map. Test cho dữ liệu phẳng không tự chứng minh deep immutability.

## 7. Trường hợp đặc biệt: Date, Map, Set và dữ liệu lồng sâu

### 7.1. Date là mutable kể cả khi biến được khai báo readonly

~~~ts
class ReservationUnsafe {
  constructor(public readonly bookedAt: Date) {}
}

const originalDate = new Date("2026-01-02T10:00:00Z");
const reservation = new ReservationUnsafe(originalDate);
originalDate.setUTCFullYear(2030);

console.log(reservation.bookedAt.getUTCFullYear()); // 2030.
reservation.bookedAt.setTime(0); // Có thể sửa Date qua getter.
~~~

`readonly bookedAt: Date` chỉ ngăn gán một `Date` khác vào thuộc tính qua API TypeScript; nó không ngăn `setTime` thay đổi nội dung object.

Một cách phòng vệ đơn giản là **lưu epoch milliseconds** hoặc sao chép Date ở cả hai chiều:

~~~ts
export class ReservationWindow {
  private constructor(
    private readonly bookedAtMillis: number
  ) {}

  static fromDate(date: Date): ReservationWindow {
    const millis = date.getTime();
    if (!Number.isFinite(millis)) {
      throw new RangeError("Invalid booking date");
    }
    return new ReservationWindow(millis);
  }

  getBookedAt(): Date {
    // Caller có thể sửa Date nhận được,
    // nhưng không thể sửa bookedAtMillis bên trong.
    return new Date(this.bookedAtMillis);
  }
}
~~~

Nếu cần giữ **múi giờ hiển thị, ngày địa phương hoặc lịch làm việc**, epoch milliseconds chưa đủ mô tả toàn bộ ngữ nghĩa. Phải bổ sung timezone/locale và quy tắc tương ứng. Bản sao chỉ bảo vệ quyền sửa, không tự giải quyết vấn đề thời gian.

### 7.2. ReadonlyMap và ReadonlySet chủ yếu là hợp đồng kiểu

~~~ts
const mutable = new Map<string, number>();
mutable.set("A", 1);

const view: ReadonlyMap<string, number> = mutable;
mutable.set("A", 7);

console.log(view.get("A")); // 7.
~~~

`ReadonlyMap` ngăn caller gọi `set` **qua biến được gõ kiểu readonly**. Alias `mutable` vẫn sửa được. Với dữ liệu Map cần độc lập, có thể tạo bản sao `new Map(source)`; nhưng đây vẫn là sao chép nông với các **giá trị là object**. Nếu không muốn tiết lộ Map nội bộ, hãy cung cấp **query method** hoặc snapshot của các entry có sao chép cần thiết.

Tương tự, `Object.freeze(map)` không khóa các thao tác `set`, `delete` ở mức trạng thái nội bộ của Map. Với Set cũng vậy. Đừng nhầm đóng băng lớp vỏ object với đóng băng collection semantics.

### 7.3. `structuredClone` không phải nút "clone mọi thứ"

JavaScript hiện đại có thể có `structuredClone`, hữu ích khi dữ liệu có hình dạng được thuật toán structured clone hỗ trợ, gồm nhiều array, object, Map, Set và Date. Tuy nhiên:

- Không phải mọi giá trị đều clone được, ví dụ các hàm hoặc một số đối tượng nền tảng.
- Prototype, phương thức và private state của class tùy biến **không được bảo toàn như một instance miền nghiệp vụ hoàn chỉnh**.
- Cloning toàn bộ đồ thị dữ liệu có thể tốn bộ nhớ và thời gian; có thể làm mất ý nghĩa về identity hay chia sẻ tham chiếu mà chương trình dựa vào.
- Chế độ **transfer** có thể chuyển quyền sở hữu buffer và khiến buffer nguồn bị detach; đó là semantics khác với việc giữ nguyên bản gốc.

Với dữ liệu domain quan trọng, thường nên **map rõ kiểu DTO → value object/domain object**, xác thực tại boundary và chỉ sao chép những trường thực sự thuộc sở hữu mới. Không nên dùng `JSON.parse(JSON.stringify(value))` như bản sao sâu tổng quát: cách này mất hoặc biến đổi các giá trị như `Date`, `undefined`, `BigInt`, `Map`, tham chiếu vòng và các kiểu khác.

## 8. Phân biệt snapshot bất biến với trạng thái sống đang cập nhật

Không phải nơi nào cũng cần bất biến lâu dài. Có ba nhu cầu thường khác nhau:

| Nhu cầu | Mô hình nên cân nhắc | Nguy cơ nếu chọn sai |
| --- | --- | --- |
| **Tính toán dựa trên một phiên bản dữ liệu** | Snapshot bất biến hoặc bản sao phòng vệ | Kết quả thay đổi giữa chừng do caller mutate |
| **State giao diện có thể cập nhật** | Immutable updates, reducer/store có API rõ hoặc mutation nội bộ kiểm soát | UI không phát hiện đổi state, khó rollback/undo |
| **Đối tượng sở hữu vòng đời trong một giao dịch** | Encapsulated mutation trong aggregate/domain object | Dồn mọi trạng thái về shared object, bypass bất biến |
| **Bộ đệm hiệu năng hoặc thuật toán** | Mutable array/buffer cục bộ, quyền sở hữu duy nhất | Sao chép tràn lan gây tốn bộ nhớ/CPU |
| **Bản ghi lịch sử đã chốt** | Snapshot lưu trữ có phiên bản và kiểm soát cập nhật | Tính lại theo policy hiện tại làm sai lịch sử |

Một state manager có thể **dùng mutation nội bộ** để tạo bản immutable cho consumer. Một domain aggregate có thể giữ private mutable field và chỉ cho phép thay đổi qua phương thức như `confirm()`. Các thiết kế này vẫn hợp lý nếu kiểm soát rõ **ai có quyền sửa, khi nào và với điều kiện gì**.

### 8.1. Thay đổi dữ liệu qua copy-on-write

Với object đơn giản, cập nhật có chủ đích qua spread:

~~~ts
type UserProfile = Readonly<{
  id: string;
  displayName: string;
  settings: Readonly<{
    theme: "light" | "dark";
    notificationsEnabled: boolean;
  }>;
}>;

function changeTheme(
  profile: UserProfile,
  theme: "light" | "dark"
): UserProfile {
  return {
    ...profile,
    settings: { ...profile.settings, theme },
  };
}
~~~

Cả object ngoài và object `settings` mới được tạo. Những phần không thay đổi có thể được chia sẻ **nếu chúng thật sự được coi là bất biến**. Đó là ý tưởng **structural sharing**: không phải clone toàn bộ dữ liệu trong mỗi thao tác.

Nếu caller vẫn giữ một alias mutable đến `profile.settings`, việc chia sẻ phần đó có thể gây lỗi. Structural sharing chỉ an toàn khi những phần được chia sẻ có quy ước bất biến được bảo vệ.

### 8.2. Sắp xếp mà không sửa dữ liệu của caller

~~~ts
type Product = Readonly<{
  sku: string;
  priceCents: number;
}>;

function sortedByPrice(
  products: readonly Product[]
): Product[] {
  // Sao chép mảng trước vì sort() thay đổi mảng tại chỗ.
  return [...products].sort(
    (a, b) => a.priceCents - b.priceCents
  );
}
~~~

Ở đây chỉ cần copy **mảng** nếu các object `Product` không bị sửa trong phép sắp xếp. Nếu caller có thể mutate từng `Product` sau đó và kết quả cần là snapshot độc lập, phải copy các phần tử nữa. Không cần deep-copy mọi object để thực hiện một phép sắp xếp đơn giản.

Một số runtime hiện đại hỗ trợ `toSorted()`, trả mảng mới, nhưng cần kiểm tra phiên bản nền tảng mục tiêu. Cả `toSorted` và `[...products].sort` đều không tự sao chép sâu phần tử object.

## 9. Async, cache và đồng thời: bất biến giúp gì và không giúp gì?

### 9.1. Snapshot trước khi chờ tác vụ bất đồng bộ

~~~ts
type DraftOrder = {
  id: string;
  lines: Array<{
    unitPriceCents: number;
    quantity: number;
  }>;
};

async function sendDraftForReview(
  draft: DraftOrder,
  send: (data: DraftOrder) => Promise<void>
): Promise<void> {
  const snapshot: DraftOrder = {
    id: draft.id,
    lines: draft.lines.map((line) => ({ ...line })),
  };
  await send(snapshot);
}
~~~

Ví dụ tạo bản sao các dòng **trước lời gọi bất đồng bộ** để việc sửa `draft` từ UI sau đó không làm thay đổi `snapshot`. Tuy nhiên, `send` có thể cố ý mutate tham số được truyền và bản snapshot ở đây vẫn mutable; nếu cần bảo vệ snapshot khỏi mọi consumer bên trong, có thể dùng hợp đồng immutable hoặc copy/freeze thêm tại ranh giới phù hợp.

Một snapshot trong bộ nhớ **không tự đảm bảo dữ liệu hiện tại trong database vẫn cùng phiên bản**. Nếu hai yêu cầu cùng sửa đơn, cần optimistic locking, version token, transaction hoặc cơ chế đồng bộ khác theo hợp đồng.

### 9.2. "Kiểm tra rồi dùng" qua `await` có thể lỗi thời

~~~ts
if (order.status === "draft") {
  await loadExternalPolicy();
  // Trong lúc chờ, trạng thái được chia sẻ có thể bị đổi ở nơi khác.
  await repository.save(order);
}
~~~

Nếu `order` là shared mutable state, câu kiểm tra đầu tiên có thể không còn đúng sau `await`. Dùng bản immutable snapshot giúp một tác vụ thấy dữ liệu **ổn định của một phiên bản**, nhưng không giải quyết được xung đột lưu trữ hoặc quyền thay đổi giữa hai tác vụ. Cần cơ chế concurrency phù hợp ở boundary lưu trữ.

### 9.3. Cache không nên phát trực tiếp trạng thái mutable

Nếu cache trả **chính object đang lưu**, một màn hình có thể vô tình chỉnh sửa dữ liệu dùng cho request khác. Các chiến lược gồm:

- Cache các value object bất biến.
- Trả snapshot/copy khi consumer được phép chỉnh sửa bản của riêng mình.
- Cung cấp query API không tiết lộ collection nội bộ.
- Quản lý version và invalidation khi dữ liệu gốc thay đổi.

Chọn dựa trên **khả năng bị mutate và chi phí sao chép**, không áp dụng deep clone cho mọi kết quả cache.

## 10. Khi nào nên dùng mutation có kiểm soát?

**Mutation không phải lúc nào cũng có hại.** Trong nhiều thuật toán, việc tạo mảng và cập nhật cục bộ là cách đơn giản và hiệu quả:

~~~ts
function cumulativeTotals(
  amounts: readonly number[]
): number[] {
  const result: number[] = [];
  let sum = 0;
  for (const amount of amounts) {
    sum += amount;
    result.push(sum);
  }
  return result;
}
~~~

Ở đây `sum` và `result` được tạo trong hàm và chưa được chia sẻ cho caller trong khi xây dựng. Mutation của chúng **không làm thay đổi dữ liệu đầu vào** và dễ theo dõi.

Các tình huống mutation có thể hợp lý:

- Bộ đệm nội bộ dùng trong thuật toán, quyền sở hữu rõ, không alias ra ngoài.
- Cấu trúc dữ liệu lớn cần cập nhật nhiều lần với ràng buộc hiệu năng đã đo.
- Domain object quản lý trạng thái riêng qua các phương thức có kiểm tra bất biến.
- Transaction/aggregate giữ trạng thái tạm trước khi commit, với cơ chế đồng bộ thích hợp.

Ngược lại, dùng nhiều biến toàn cục, singleton mutable, public setter không giới hạn hoặc trả tham chiếu internal collection cho mọi caller thường làm khó kiểm soát thay đổi.

### 10.1. Đánh giá chi phí hiệu năng

Sao chép một mảng `n` phần tử thường có chi phí thời gian và bộ nhớ tỷ lệ với `n`. Sao chép sâu có thể phải duyệt toàn bộ đồ thị dữ liệu và tạo nhiều cấp phát mới. Dùng immutable update một cách ngây thơ trong vòng lặp lớn có thể dẫn đến chi phí cao hơn mutation cục bộ rất nhiều.

| Kỹ thuật | Lợi ích | Chi phí/rủi ro |
| --- | --- | --- |
| Clone nông trước `sort` | Không thay đổi thứ tự mảng nguồn | O(n) cấp phát cho mảng mới; phần tử vẫn chung |
| Copy mỗi dòng lúc nhận/trả | Ngăn mutation xuyên boundary của record phẳng | O(n) thời gian/bộ nhớ cho mỗi lần copy |
| Deep copy toàn bộ dữ liệu | Tách nhiều alias lồng nhau | Tốn tài nguyên; có thể phá identity/prototype/semantics |
| Immutable update với structural sharing | Không phải copy mọi nhánh của cây dữ liệu | Cần ràng buộc mọi nhánh được chia sẻ là bất biến |
| Mutation nội bộ độc quyền | Ít cấp phát, dễ tối ưu hot path | Phải ngăn alias thoát ra ngoài và bảo vệ bất biến |

Nếu đường chạy có giới hạn latency, CPU hoặc bộ nhớ nghiêm ngặt, hãy đo với **dữ liệu đại diện** trước/sau. Đừng bỏ defensive copy tại boundary quan trọng chỉ vì giả định "copy luôn chậm"; cũng đừng deep-copy dữ liệu lớn ở mọi lượt đọc nếu không có nhu cầu bảo vệ.

## 11. Quy trình refactoring theo rủi ro và phạm vi

~~~mermaid
flowchart TD
    A["Phát hiện shared mutable data"] --> B["Xác định nơi tạo, giữ và sửa dữ liệu"]
    B --> C["Liệt kê bất biến và hợp đồng của caller"]
    C --> D{"Có cần chia sẻ quyền thay đổi không?"}
    D -- "Có, được kiểm soát" --> E["Giữ mutation có chủ sở hữu; làm rõ API và đồng bộ"]
    D -- "Không" --> F["Chọn snapshot, defensive copy hoặc immutable update"]
    F --> G{"Dữ liệu lồng sâu hay kiểu đặc biệt?"}
    G -- "Có" --> H["Map/copy đúng cấu trúc, kiểm tra Date/Map/Set"]
    G -- "Không" --> I["Copy nông phù hợp + bảo vệ phần tử nếu cần"]
    H --> J["Test aliasing, invariants và consumer"]
    I --> J
    E --> J
    J --> K["Đo hiệu năng và kiểm tra compatibility khi liên quan"]
    K --> L{"Bảo toàn hợp đồng và giảm rủi ro?"}
    L -- "Có" --> M["Hoàn tất theo phạm vi đã chọn"]
    L -- "Chưa" --> N["Điều chỉnh hoặc hoàn tác"]
~~~

### Bước 1 — Nêu triệu chứng cụ thể

Ví dụ: "Khi UI sắp xếp kết quả tìm kiếm, thứ tự danh sách gốc trong cache thay đổi", hoặc "một class có private field nhưng getter trả mảng có thể sửa". Những phát biểu có thể tái hiện này có giá trị hơn "có quá nhiều mutable data".

### Bước 2 — Tìm đường giữ tham chiếu

Đọc constructor, factory, getter, setter, repository, cache, event handler và lời gọi async. Vẽ ai sở hữu object ban đầu, ai nhận cùng tham chiếu và ai có thể mutate nó. Trong JavaScript, cần xem cả `sort`, `splice`, `push`, phép gán object, `Map.set`, `Set.add`, setter của Date và cả thư viện có thể thay dữ liệu nhận vào.

### Bước 3 — Xác nhận bất biến và hợp đồng bên ngoài

Nếu caller trước đây được phép sửa trực tiếp mảng để cập nhật state, đổi getter sang trả copy **sẽ thay đổi hành vi**: caller sửa bản sao nhưng object gốc không cập nhật. Cần làm rõ đó là lỗi đang được sửa hay hợp đồng đã tồn tại và có consumer dựa vào. Với API công khai, có thể cần deprecation hoặc adapter trước khi chuyển hoàn toàn sang kiểu bất biến.

### Bước 4 — Chọn nơi bảo vệ nhỏ nhất có ý nghĩa

| Vấn đề | Kỹ thuật cân nhắc | Cẩn trọng |
| --- | --- | --- |
| Constructor giữ mảng mutable từ caller | **Defensive Copy on Input** | Với phần tử object cần copy hoặc immutable guarantee |
| Getter trả collection nội bộ | **Defensive Copy on Output** / query API | Tránh clone quá nhiều với dữ liệu lớn |
| Public field cho phép trạng thái sai | **Encapsulate Variable/Field**, method có guard | Có thể ảnh hưởng caller cũ; cần test contract |
| Hàm mutate input dù tên gợi tính toán | **Separate Query from Modifier**, tạo kết quả mới | Kiểm tra side effect được consumer dựa vào |
| State cập nhật ở nhiều nơi | **Immutable update** hoặc ownership rõ | Không tự giải quyết race condition đa giao dịch |
| Cấu trúc lồng sâu được chia sẻ | Value object bất biến / structural sharing | Tránh shallow copy tạo cảm giác an toàn giả |
| Mã chạy nóng cần mutation | Giữ mutation nội bộ không thoát alias | Cần profiler/benchmark và test bất biến |

### Bước 5 — Viết test "đầu vào bị sửa" và "đầu ra bị sửa"

Đối với hàm hoặc class có ownership độc lập, ít nhất phải kiểm tra:

1. Input cũ bị sửa sau khi tạo không làm ảnh hưởng đối tượng.
2. Output/snapshot bị sửa không làm ảnh hưởng đối tượng.
3. Cập nhật qua API hợp lệ tạo trạng thái mới đúng.
4. Bản cũ vẫn nguyên vẹn nếu hợp đồng hứa bất biến.
5. Dữ liệu sai vẫn bị từ chối ở boundary.
6. Những trạng thái cần đồng bộ (database, cache, event) được xử lý ở đúng ranh giới.

### Bước 6 — So sánh hành vi và chi phí

Chạy unit tests, integration/contract tests nếu cần. Kiểm tra hình dạng DTO, serialization, identity của object, equality, điều kiện biên và tính nhất quán theo thời điểm. Với hot path, benchmark về số cấp phát, độ trễ và bộ nhớ. Nếu copy làm mất hành vi hợp lệ, điều chỉnh ranh giới chứ không lặng lẽ đổi nghĩa.

## 12. Mối liên hệ với những code smell khác

| Code smell | Mutable data có thể đóng vai trò gì? | Hướng điều tra |
| --- | --- | --- |
| **Long Method** | Nhiều bước thay đổi chung một object khiến người đọc phải nhớ trạng thái sau mỗi bước | Tách giai đoạn, hạn chế biến chia sẻ hoặc dùng dữ liệu đầu ra có tên |
| **Large Class** | Một lớp giữ nhiều mutable fields cho các trách nhiệm không liên quan | Phân lại ownership theo bất biến và lý do thay đổi |
| **Duplicate Code** | Nhiều nơi tự copy, validate, normalize hoặc cập nhật cùng dữ liệu | Xác nhận cùng semantics rồi tập trung quy tắc |
| **Feature Envy** | Một service liên tục sửa các trường của domain object khác | Chuyển hành vi về nơi sở hữu hoặc cung cấp API có ý nghĩa |
| **Shotgun Surgery** | Một thay đổi trạng thái yêu cầu cập nhật nhiều consumer/cache/observer | Xác định nguồn chân lý, giảm những nơi trực tiếp mutate |
| **Data Class** | Object chỉ chứa public field/setter, cho nhiều nơi phá bất biến | Encapsulate Field, Move Method hoặc domain module có kiểm soát |
| **Mutable Data** | Nhiều alias hoặc thời điểm cập nhật không rõ | Defensive copy, immutable update, ownership và test |

Không có phép đổi tự động "Mutable Data → Object.freeze toàn bộ". Một thay đổi tốt phải bảo vệ đúng bất biến mà không biến mọi cập nhật nhỏ thành việc copy dữ liệu khổng lồ hoặc tạo ranh giới giả.

## 13. Những tình huống nên cân nhắc khác nhau

### Tình huống A — Mảng truyền vào bị sắp xếp trong hàm báo cáo

~~~ts
function sortedSales(sales: Sale[]): Sale[] {
  return sales.sort((a, b) => a.amountCents - b.amountCents);
}
~~~

`sort` sửa mảng của caller. Nếu hàm có hợp đồng "trả danh sách đã sắp xếp mà không sửa input", nên dùng `[...sales].sort(...)` hoặc `toSorted` khi runtime phù hợp. Nếu caller cố ý yêu cầu sort tại chỗ để tránh cấp phát, đổi sang copy có thể làm sai contract. Cần test và đặt tên/kiểu dữ liệu rõ.

### Tình huống B — Getter trả Date và không có setter

Một `Invoice` có `readonly issuedAt: Date`. Caller lấy `issuedAt`, gọi `setFullYear` và thay đổi ngày phát hành. Đây là alias tới object mutable. Có thể lưu epoch milliseconds hoặc trả bản `new Date(...)`; nếu hóa đơn lịch sử đã chốt, nên bảo vệ trạng thái và test tương ứng.

### Tình huống C — Cache trả object dùng chung cho nhiều request

Một cache ghi `customerPreferences` rồi trả nguyên object cho từng request. Request A sửa `theme` để hiển thị thử, request B thấy kết quả không mong đợi.

**Hướng đánh giá:** xác định cache là nơi sở hữu state hay chỉ cung cấp snapshot; dùng value object bất biến, copy-on-read hoặc một API update có kiểm soát. Nếu preferences chứa dữ liệu lồng sâu, shallow copy của object ngoài không đủ.

### Tình huống D — Một vòng lặp tạo mảng hàng triệu phần tử

Pipeline xử lý telemetry tạo mảng kết quả mới bằng `push` trong một hàm nội bộ, không chia sẻ mảng trong khi đang xây dựng. Có người yêu cầu thay bằng spread ở mỗi vòng để "immutable".

**Hướng đánh giá:** mutation cục bộ có chủ sở hữu rõ là hợp lý. Spread sau mỗi phần tử có thể tạo nhiều bản sao không cần thiết. Giữ giải pháp có độ phức tạp phù hợp và chỉ công bố kết quả ở ranh giới; đo hiệu năng nếu có ràng buộc.

### Tình huống E — Trạng thái đơn hàng được chia sẻ qua nhiều async task

Một object `Order` mutable được truyền cho các tác vụ xác nhận, gửi email và cập nhật cache. Trong lúc tác vụ gửi email chờ I/O, trạng thái và địa chỉ bị cập nhật.

**Hướng đánh giá:** chốt một snapshot các trường cần gửi tại thời điểm nghiệp vụ đã xác nhận, nhưng vẫn phải kiểm tra transaction, version và idempotency. Immutable snapshot ngăn đổi dữ liệu trong tác vụ, **không tự bảo đảm giao dịch phân tán nhất quán**.

### Tình huống F — `structuredClone` được dùng để clone domain entity

Một nhóm gọi `structuredClone(order)` rồi mong bản sao vẫn có phương thức `order.confirm()`, private state và bất biến constructor. Kết quả không còn hành vi như domain entity.

**Hướng đánh giá:** không dùng generic cloning để thay tái tạo domain object. Hãy xuất snapshot DTO phù hợp, validate và hydrate qua factory; test round trip, phiên bản schema và dữ liệu lịch sử.

### Tình huống G — Mọi lần đọc đều deep clone để "an toàn"

Một service trả về cây dữ liệu lớn, mỗi query đều deep-clone toàn bộ. Profiler cho thấy cấp phát tăng mạnh và p99 latency vượt giới hạn. Dữ liệu thực ra chỉ cần đọc và được giữ nội bộ sau khi hydrate.

**Hướng đánh giá:** xác nhận consumer có thật sự cần bản mutable hay không. Có thể cung cấp read-only view dưới hợp đồng được kiểm soát, value object, query API hoặc snapshot nông khi phần tử được bảo vệ. Đo lại sau thay đổi và kiểm tra không mở đường mutation mới.

## 14. Checklist review dữ liệu khả biến

- [ ] Đã xác định **ai tạo, sở hữu và có quyền sửa** dữ liệu.
- [ ] Đã tìm những alias có thể chia sẻ: input, getter, cache, event, closure, async task.
- [ ] Đã phân biệt **`const`, `readonly`, `Object.freeze`** và sự bất biến thật tại runtime.
- [ ] Đã kiểm tra **sao chép nông so với cấu trúc lồng sâu**, không chỉ copy mảng ngoài.
- [ ] Đã xem `Date`, `Map`, `Set`, class instance hoặc kiểu đặc biệt có semantics mutable riêng không.
- [ ] Đã xác nhận **bất biến nghiệp vụ**, đơn vị đo, giá trị hợp lệ và thời điểm hiệu lực.
- [ ] Đã xem caller có phụ thuộc vào mutation trực tiếp, reference identity hoặc các side effect cũ không.
- [ ] Đã viết test cho **input mutation, output mutation, cập nhật phiên bản mới và dữ liệu không hợp lệ**.
- [ ] Đã phân biệt snapshot trong bộ nhớ với **đồng bộ database và các transaction đồng thời**.
- [ ] Đã dùng defensive copy ở ranh giới cần thiết và mutation cục bộ khi phù hợp.
- [ ] Đã cân nhắc chi phí O(n), cấp phát, structural sharing và benchmark ở hot path.
- [ ] Đã kiểm tra kết quả refactoring làm **quyền sở hữu và đường thay đổi rõ hơn**, chứ không chỉ đổi cú pháp.

### Ghi nhớ

**Dữ liệu bất biến và bản sao phòng vệ hữu ích khi chúng ngăn một thành phần sửa trạng thái mà thành phần khác đang sở hữu hoặc dựa vào.** Hãy bắt đầu từ vấn đề aliasing và bất biến cụ thể, sao chép đúng mức ở cả chiều nhận và trả dữ liệu, rồi cung cấp API cập nhật có ý nghĩa nếu cần tạo phiên bản mới. Đừng nhầm `readonly` hoặc `Object.freeze` nông với bất biến tuyệt đối; cũng đừng từ bỏ mutation cục bộ hiệu quả khi nó được kiểm soát. Refactoring đúng là refactoring làm hành vi **dễ hiểu, dễ kiểm chứng và an toàn hơn**, với chi phí phù hợp.
