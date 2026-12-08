# Phát hiện thay đổi trạng thái ngoài dự kiến qua tham chiếu dùng chung

Hãy hình dung người dùng mở màn hình xem trước đơn hàng. Màn hình chỉ cần hiển thị các sản phẩm theo thứ tự mã hàng và gắn nhãn “mua số lượng lớn”. Nhưng sau khi mở màn hình, danh sách trong giỏ hàng lại đổi thứ tự, và thuộc tính sản phẩm trong bộ nhớ cũng bị thêm nhãn. **Một thao tác được kỳ vọng chỉ đọc dữ liệu đã vô tình thay đổi trạng thái mà những phần khác cùng nhìn thấy.**

Đây là một tình huống đặc trưng của code smell **Mutable Data** (*dữ liệu khả biến*): nhiều thành phần giữ tham chiếu đến cùng một đối tượng hoặc cấu trúc có thể sửa, trong khi ranh giới **ai được quyền sửa, sửa khi nào và ai sẽ quan sát thay đổi** không rõ ràng.

Trong chương **Dữ liệu khả biến** thuộc mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, bài học này tập trung vào **cách phát hiện thay đổi trạng thái ngoài dự kiến qua tham chiếu dùng chung**. Giống các smell như *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy* hay *Shotgun Surgery*, dấu hiệu cần được kiểm chứng bằng luồng dữ liệu, ngữ cảnh, test và bằng chứng; không nên biến mọi đối tượng thành bất biến theo một công thức máy móc.

**Mục tiêu học tập:** nhận biết alias và mutation, phân tích tác động lan truyền qua đối tượng chia sẻ, phát hiện phép ghi ẩn, kiểm thử một hàm được kỳ vọng “chỉ đọc”, refactor bằng bản sao hoặc kết quả mới, đồng thời nhận ra các trường hợp mutation có chủ đích vẫn hợp lý.

## 1. Vấn đề không chỉ là “dùng `let` thay vì `const`”

Trong JavaScript/TypeScript, biến tham chiếu tới object có thể được sao chép mà **không sao chép object**. Hai biến trỏ tới cùng một object được gọi là các **alias**. Sửa thuộc tính qua một alias có thể được thấy từ alias còn lại.

```ts
const cart = {
  status: "draft",
  items: [{ sku: "BOOK-01", quantity: 1 }],
};

const anotherView = cart; // Hai biến tham chiếu cùng object.
anotherView.items[0].quantity = 3;

console.log(cart.items[0].quantity); // 3
console.log(anotherView === cart);    // true
```

`const` ngăn **gán lại binding** `cart`, nhưng không ngăn sửa thuộc tính của object hay phần tử mảng nằm dưới binding đó.

Một hàm có thể không có dòng `cart = ...` mà vẫn thay đổi `cart.items[0].quantity` hoặc mảng `cart.items`. Vì vậy, việc tìm kiếm các phép gán trực tiếp cho tên biến **không đủ** để nhận diện mutation.

### Từ vựng cần phân biệt

| Khái niệm | Định nghĩa thực dụng | Ví dụ |
| --- | --- | --- |
| **Shared reference** | Nhiều biến/thành phần tham chiếu cùng object hoặc collection. | `const view = order.address` |
| **Alias** | Một tên khác để truy cập cùng đối tượng. | `const other = original` |
| **Mutation** | Thay đổi trạng thái của đối tượng đã tồn tại. | `item.quantity++`, `items.sort(...)` |
| **Unexpected mutation** | Thay đổi mà hợp đồng của caller hoặc thành phần quan sát không dự kiến. | Hàm `preview` sửa giỏ hàng thật. |
| **Shallow copy** | Tạo object/mảng ngoài mới nhưng các object lồng bên trong có thể vẫn chung tham chiếu. | `{ ...order }`, `[...items]` |
| **Defensive copy / snapshot** | Tạo dữ liệu độc lập đủ sâu cho những trường cần bảo vệ tại một ranh giới. | Ánh xạ các trường cần lưu thành DTO mới. |
| **Immutable value** | Giá trị không thay đổi sau khi tạo, theo hợp đồng được thực thi ở mức phù hợp. | `Money` value object với phép cộng trả instance mới. |

**Mutable không đồng nghĩa sai.** Một đơn hàng chuyển từ `draft` sang `submitted` có thể là mutation nghiệp vụ hợp lệ. Smell xuất hiện khi **tác động không được sở hữu, dự đoán hoặc kiểm chứng rõ ràng**, dẫn đến dữ liệu bị sửa từ nơi tưởng chỉ đọc.

## 2. Quan sát đồ thị tham chiếu trước khi truy lỗi

Hai thành phần có thể chia sẻ **object gốc**, **mảng con** hoặc **item bên trong mảng**. Chỉ cần một cấp còn được chia sẻ là mutation vẫn có thể lan truyền.

```ts
const product = {
  sku: "P-01",
  tags: ["fragile"],
};

const cart = {
  items: [product],
};

const screenItems = cart.items;           // Cùng mảng.
const firstProduct = cart.items[0];       // Cùng object phần tử.
const copiedCart = { ...cart };           // Object ngoài mới.
const copiedItems = [...cart.items];      // Mảng ngoài mới.

console.log(screenItems === cart.items);           // true
console.log(copiedCart === cart);                   // false
console.log(copiedCart.items === cart.items);       // true
console.log(copiedItems === cart.items);            // false
console.log(copiedItems[0] === cart.items[0]);      // true

firstProduct.tags.push("gift");
console.log(copiedItems[0].tags); // ["fragile", "gift"]
```

**Kết luận từ ví dụ:**

- `{ ...cart }` tạo một object ngoài mới, nhưng `items` vẫn trỏ tới mảng cũ.
- `[...cart.items]` tạo mảng mới; mỗi phần tử object vẫn trỏ tới object cũ.
- Việc sao chép một cấp có thể **đủ** nếu chỉ cần sắp xếp mảng mới mà không sửa item; nhưng **không đủ** nếu code còn sửa thuộc tính item hoặc cấu trúc lồng nhau.

### Sơ đồ quan hệ

```mermaid
flowchart TD
    C["cart"] --> A["items: Array"]
    U["screenItems"] --> A
    K["copiedCart"] --> A
    A --> P["product P-01"]
    I["firstProduct"] --> P
    P --> T["tags: Array"]
    S["copiedItems: Array mới"] --> P
```

Sơ đồ này thể hiện **hai mảng khác nhau vẫn có thể cùng giữ một phần tử**. Khi điều tra, hãy hỏi: **giá trị nào thực sự bị thay đổi, và những đường tham chiếu nào đi tới nó?**

## 3. Những phép ghi ẩn thường bị bỏ sót

Không phải mutation nào cũng biểu diễn bằng dấu `=`. Cần nhận ra những thao tác làm thay đổi object/mảng đã có:

| Thao tác | Có thể thay đổi gì? | Cách kiểm tra |
| --- | --- | --- |
| `items.push(item)`, `splice`, `pop`, `shift` | Thành phần và độ dài mảng gốc. | Có alias nào đang giữ mảng? |
| `items.sort(compare)`, `reverse()` | **Thứ tự mảng gốc**, không chỉ thứ tự hiển thị. | Caller có mong mảng nguồn giữ nguyên thứ tự? |
| `item.tags.push("bulk")` | Mảng lồng bên trong một item. | Item này có được dùng ở nơi khác không? |
| `order.totalVnd += feeVnd` | Thuộc tính của object đã có. | Ai sở hữu phép ghi? |
| `Object.assign(target, patch)` | Các thuộc tính trên **target**. | `target` có phải object chia sẻ? |
| `map.set(key, value)`, `set.add(value)` | Nội dung `Map` hoặc `Set`. | Collection có được các phần khác dùng chung? |
| `date.setHours(...)` | Nội dung object `Date`. | Có component giữ cùng instance `Date`? |
| Hàm library có hậu tố `InPlace` hoặc API với tham số đầu ra | Có thể sửa dữ liệu được truyền vào. | Đọc hợp đồng và test của API, không suy đoán từ tên. |
| Setter, proxy hoặc method domain | Có thể cập nhật trạng thái gián tiếp. | Trace lời gọi thực tế và side effect. |

Ví dụ, `Array.prototype.sort` và `reverse` sửa **mảng nhận lệnh**. `map` và `filter` tạo mảng kết quả mới, nhưng **callback của chúng vẫn có thể sửa các object phần tử**. Một API trả giá trị mới không bảo đảm mọi thao tác bên trong là thuần.

```ts
const items = [{ sku: "A", quantity: 1 }];

const labels = items.map(item => {
  item.quantity += 1; // Mutation, dù dùng map.
  return item.sku;
});

console.log(items[0].quantity); // 2
console.log(labels);            // ["A"]
```

Nếu hàm có tên `get...`, `preview...` hoặc `calculate...` mà ghi vào đầu vào, cache chia sẻ hoặc một service, đó là **tín hiệu cần kiểm tra hợp đồng tên hàm và tác dụng phụ**; không kết luận chỉ dựa trên tiền tố tên.

## 4. Ca xuyên suốt: xem trước giỏ hàng vô tình sửa dữ liệu nguồn

Giả sử một hệ thống checkout giữ giỏ hàng trong store chung. Màn hình thanh toán và màn hình giỏ hàng cùng tham chiếu tới các item. Yêu cầu được xác nhận:

1. Bản xem trước hiển thị sản phẩm theo **thứ tự mã SKU tăng dần**.
2. Với dòng hàng có số lượng từ **3 trở lên**, bản xem trước thêm nhãn `"bulk"` vào **danh sách nhãn hiển thị** nếu chưa có.
3. Bản xem trước tính `lineTotalVnd = unitPriceVnd × quantity` và cộng thành `totalVnd`.
4. **Thao tác tạo bản xem trước không được thay đổi giỏ hàng nguồn**, kể cả thứ tự item và danh sách nhãn gốc.
5. Các giá trị tiền và số lượng đã được kiểm tra ở boundary; phép toán nằm trong miền số nguyên an toàn của JavaScript.

Trong ca này, thứ tự item và nhãn nguồn là dữ liệu có ý nghĩa: màn hình khác đang dùng chúng. Nếu bị sửa, kết quả ngoài màn hình preview có thể vẫn đúng nên bug dễ bị bỏ sót.

### 4.1. Bản trước refactoring: ranh giới ghi bị che giấu

```ts
type MutableCartItem = {
  sku: string;
  unitPriceVnd: number;
  quantity: number;
  tags: string[];
};

type MutableCart = {
  items: MutableCartItem[];
};

type PreviewLine = Readonly<{
  sku: string;
  lineTotalVnd: number;
  labels: readonly string[];
}>;

type CartPreview = Readonly<{
  lines: readonly PreviewLine[];
  totalVnd: number;
}>;

function buildCartPreview(cart: MutableCart): CartPreview {
  // sort sửa ngay mảng cart.items.
  const orderedItems = cart.items.sort((a, b) =>
    a.sku.localeCompare(b.sku)
  );

  const lines = orderedItems.map(item => {
    // push sửa mảng tags nằm trong item được chia sẻ.
    if (item.quantity >= 3 && !item.tags.includes("bulk")) {
      item.tags.push("bulk");
    }

    return {
      sku: item.sku,
      lineTotalVnd: item.unitPriceVnd * item.quantity,
      labels: [...item.tags],
    };
  });

  return {
    lines,
    totalVnd: lines.reduce(
      (sum, line) => sum + line.lineTotalVnd,
      0
    ),
  };
}
```

Hàm trả một object preview mới nên người review có thể tưởng nó không làm gì ngoài tính toán. Nhưng có **hai mutation** ở dữ liệu nguồn:

- `cart.items.sort(...)` thay đổi thứ tự của mảng `items` trên giỏ hàng.
- `item.tags.push("bulk")` thay đổi tags của từng item đủ điều kiện, dù `labels: [...item.tags]` ở câu lệnh sau có tạo mảng mới.

### 4.2. Quan sát bug ở hai thành phần cùng giữ tham chiếu

```ts
const cart: MutableCart = {
  items: [
    {
      sku: "Z-09",
      unitPriceVnd: 10_000,
      quantity: 3,
      tags: ["fragile"],
    },
    {
      sku: "A-01",
      unitPriceVnd: 20_000,
      quantity: 1,
      tags: [],
    },
  ],
};

const cartScreenItems = cart.items;
const selectedItem = cart.items[0]; // Item Z-09.

const preview = buildCartPreview(cart);

console.log(preview.lines.map(line => line.sku));  // ["A-01", "Z-09"]
console.log(preview.totalVnd);                    // 50_000
console.log(cartScreenItems.map(item => item.sku)); // ["A-01", "Z-09"]
console.log(selectedItem.tags);                   // ["fragile", "bulk"]
console.log(cartScreenItems === cart.items);      // true
```

Đây là ví dụ độc lập sử dụng hàm `buildCartPreview` ở mục 4.1. `cartScreenItems` là alias của mảng nguồn; `selectedItem` là alias của item `Z-09`. Sau khi mở preview:

1. Màn hình giỏ hàng có thể quan sát **thứ tự sản phẩm đã thay đổi** dù không yêu cầu sắp xếp.
2. Component đang hiển thị `selectedItem` thấy nhãn `"bulk"` xuất hiện, dù người dùng chưa chỉnh sửa giỏ.
3. Các test chỉ kiểm tra `preview.totalVnd === 50_000` đều có thể **xanh** trong khi hợp đồng không-mutation bị vi phạm.

**Chú ý:** vì `sort` chỉ sắp xếp mảng, `selectedItem` vẫn là object `Z-09` ngay cả khi `cart.items[0]` đã chuyển thành `A-01`. Điều này còn tạo nguy cơ một component lưu “item đang chọn” theo **vị trí** bị lệch với component lưu item theo **tham chiếu**.

### 4.3. Vẽ đường đọc và đường ghi

```mermaid
flowchart LR
    UI["CartScreen"] --> AR["cart.items"]
    P["buildCartPreview"] -->|sort: ghi thứ tự| AR
    AR --> ITEM["CartItem Z-09"]
    D["SelectedItemPanel"] --> ITEM
    P -->|push: ghi tags| TAG["Z-09.tags"]
    ITEM --> TAG
    P --> OUT["CartPreview mới"]
```

Đường dẫn `CartScreen → cart.items` không phải đường gọi chức năng preview. Nhưng do cả hai dùng chung mảng, một ghi ở preview **trở thành thay đổi có thể quan sát ở CartScreen**. Đó chính là lý do không nên chỉ đọc call graph; cần truy vết **reference graph** và các phép ghi.

## 5. Refactor giữ nguyên kết quả nhưng không sửa nguồn

Giữ quy tắc hiển thị, thứ tự SKU và phép tính như trước; chỉ loại bỏ mutation ngoài ý muốn.

### 5.1. Dùng mảng mới để sắp xếp, tạo nhãn hiển thị riêng

```ts
type CartItem = Readonly<{
  sku: string;
  unitPriceVnd: number;
  quantity: number;
  tags: readonly string[];
}>;

type Cart = Readonly<{
  items: readonly CartItem[];
}>;

type PreviewLine = Readonly<{
  sku: string;
  lineTotalVnd: number;
  labels: readonly string[];
}>;

type CartPreview = Readonly<{
  lines: readonly PreviewLine[];
  totalVnd: number;
}>;

export function buildCartPreview(cart: Cart): CartPreview {
  // Sao chép mảng ngoài; sort chỉ sửa bản sao.
  const orderedItems = [...cart.items].sort((a, b) =>
    a.sku.localeCompare(b.sku)
  );

  const lines = orderedItems.map(item => {
    // Không ghi vào item.tags: nhãn bulk chỉ thuộc bản xem trước.
    const labels = [...item.tags];
    if (item.quantity >= 3 && !labels.includes("bulk")) {
      labels.push("bulk");
    }

    return {
      sku: item.sku,
      lineTotalVnd: item.unitPriceVnd * item.quantity,
      labels,
    };
  });

  return {
    lines,
    totalVnd: lines.reduce(
      (sum, line) => sum + line.lineTotalVnd,
      0
    ),
  };
}
```

Ở đoạn sau, các kiểu và hàm được trình bày như **phiên bản thay thế độc lập** cho đoạn ở mục 4.1, không đặt hai định nghĩa cùng tên trong một file. Kết quả preview vẫn:

| Kết quả | Trước | Sau |
| --- | --- | --- |
| Thứ tự SKU trên preview | `A-01`, `Z-09` | `A-01`, `Z-09` |
| Nhãn trên dòng `Z-09` | `["fragile", "bulk"]` | `["fragile", "bulk"]` |
| Tổng tiền | 50.000đ | 50.000đ |
| Thứ tự trong giỏ nguồn | **Bị đổi** | **Giữ nguyên** |
| Nhãn trên item nguồn `Z-09` | **Bị thêm "bulk"** | **Giữ nguyên** |

Đây không chỉ là thay đổi thẩm mỹ: nó **sửa bug về tác dụng phụ** trong ví dụ vì hợp đồng đã khẳng định thao tác preview phải chỉ đọc. Với codebase thật, cần có acceptance test hoặc xác nhận của owner trước khi gọi tác dụng phụ cũ là bug; nếu có caller đã vô tình dựa vào mutation, phải chuyển caller đó theo thiết kế được duyệt.

### 5.2. Vì sao bản sao nông ở đây là đủ?

`[...cart.items]` tạo mảng mới nhưng các phần tử vẫn là **cùng object**. Điều đó **an toàn trong phạm vi hàm đã sửa** vì nó chỉ đọc thuộc tính của mỗi item, không gán lại `item.quantity`, không ghi vào `item.tags` và không chuyển alias cho một collaborator có thể sửa nó.

Nếu một bước sau làm `orderedItems[0].quantity++` hoặc truyền item vào hàm có thể mutate, bản sao mảng **không còn đủ**. Quy tắc là **sao chép đến mức cần để cô lập những thao tác ghi thực sự có thể xảy ra**, không giả định “đã spread là immutable”.

### 5.3. Kiểm thử cả kết quả lẫn trạng thái đầu vào

Ví dụ Vitest (giả định `buildCartPreview` được export từ `cart-preview.ts` như ở đoạn sau):

```ts
import { expect, it } from "vitest";
import { buildCartPreview } from "./cart-preview";

it("tạo preview đúng nhưng giữ nguyên cả giỏ nguồn", () => {
  const cart = {
    items: [
      {
        sku: "Z-09",
        unitPriceVnd: 10_000,
        quantity: 3,
        tags: ["fragile"],
      },
      {
        sku: "A-01",
        unitPriceVnd: 20_000,
        quantity: 1,
        tags: [],
      },
    ],
  };

  const before = structuredClone(cart);
  const originalItems = cart.items;
  const originalFirstItem = cart.items[0];

  const result = buildCartPreview(cart);

  expect(result).toEqual({
    lines: [
      { sku: "A-01", lineTotalVnd: 20_000, labels: [] },
      { sku: "Z-09", lineTotalVnd: 30_000, labels: ["fragile", "bulk"] },
    ],
    totalVnd: 50_000,
  });
  expect(cart).toEqual(before); // Không thay bất kỳ dữ liệu nguồn nào.
  expect(cart.items).toBe(originalItems);
  expect(cart.items[0]).toBe(originalFirstItem);
});

it("gọi nhiều lần không tích lũy nhãn vào nguồn", () => {
  const cart = {
    items: [{
      sku: "Z-09",
      unitPriceVnd: 10_000,
      quantity: 3,
      tags: ["fragile"],
    }],
  };

  const first = buildCartPreview(cart);
  const second = buildCartPreview(cart);

  expect(first).toEqual(second);
  expect(cart.items[0].tags).toEqual(["fragile"]);
  expect(first.lines[0].labels).toEqual(["fragile", "bulk"]);
});

it("không thêm nhãn bulk nếu số lượng dưới 3", () => {
  const result = buildCartPreview({
    items: [{
      sku: "A-01", unitPriceVnd: 20_000,
      quantity: 2, tags: ["fragile"],
    }],
  });

  expect(result.lines[0].labels).toEqual(["fragile"]);
  expect(result.totalVnd).toBe(40_000);
});
```

`structuredClone` được dùng ở đây với **object dữ liệu thuần** và môi trường hỗ trợ API này; nó tạo bản sao sâu của những cấu trúc dữ liệu được hỗ trợ để so giá trị trước/sau. Không nên mặc định nó sao chép được function, mọi class instance, resource handle hoặc toàn bộ đối tượng framework. Nếu runtime không hỗ trợ, có thể lập snapshot thủ công theo schema hoặc dùng công cụ phù hợp.

Kiểm tra `toEqual(before)` xác nhận **giá trị nguồn không đổi**, còn `toBe(originalItems)` và `toBe(originalFirstItem)` giúp đảm bảo **danh tính tham chiếu** của mảng và item cũng không bị thay bất ngờ. Kiểm thử lặp lại giúp phát hiện hàm vô tình tích lũy trạng thái theo số lần gọi.

**Lưu ý:** các test này không “chứng minh mọi code là bất biến”; chúng bảo vệ hợp đồng của đường gọi được kiểm tra. Với hệ thống thật, cần thêm kiểm thử integration cho store, persistence hoặc các subscriber có thể quan sát tác dụng phụ.

## 6. Dấu hiệu phụ: thay đổi xảy ra xa nơi phát sinh

Mutation qua tham chiếu dùng chung khó chẩn đoán vì **nơi biểu hiện lỗi không phải nơi tạo lỗi**:

1. **A tạo và sở hữu dữ liệu.** Ví dụ `CartStore` giữ `cart.items`.
2. **B nhận cùng tham chiếu.** Ví dụ component preview nhận `cart`.
3. **B sửa đối tượng.** `sort` hoặc `push`, đôi khi nằm sâu trong helper.
4. **C quan sát trạng thái khác dự kiến.** Ví dụ màn giỏ hàng, kiểm kê hoặc callback dùng cùng item.

Khi bug báo “màn A tự đổi thứ tự”, việc chỉ đọc các câu lệnh trong màn A có thể không tìm ra nguyên nhân. Phải truy **nguồn cấp dữ liệu và tất cả nơi có quyền ghi**.

### Dùng bảng writer–reader

| Dữ liệu chia sẻ | Ai tạo/sở hữu? | Ai đọc? | Ai có thể ghi? | Quy tắc mong muốn |
| --- | --- | --- | --- | --- |
| `cart.items` | Cart store | Giỏ hàng, checkout preview, audit | Hành động chỉnh giỏ | Preview không được sort mảng nguồn. |
| `CartItem.tags` | Cart store | Preview, nhãn trong giỏ | Hành động quản lý tag được phê duyệt | Nhãn suy ra chỉ được tạo ở preview. |
| `order.shippingAddress` | Order aggregate | UI, label service | Command đổi địa chỉ hợp lệ | Không được sửa từ formatter. |
| `config.rateTable` | Configuration service | Pricing, reporting | Quy trình cập nhật cấu hình | Không bị mutate bởi các service chỉ đọc. |

Bảng này là **giả định ownership** để người học thực hành, không phải mô tả mọi kiến trúc. Trong hệ thống thực, owner và quyền ghi phải lấy từ thiết kế, hợp đồng và các đường gọi thực tế.

### Dấu vết runtime giúp xác minh nhưng không thay thế hợp đồng

Khi cần điều tra tại môi trường dev/test, có thể:

- Đặt breakpoint tại các điểm ghi như `sort`, `splice`, `set` hoặc setter.
- Quan sát identity bằng `===` với những object nghi dùng chung.
- Ghi snapshot giá trị trước/sau **ở phạm vi có kiểm soát** để xác định lần gọi nào tạo sai khác.
- Theo dõi action/event được phát trước khi lỗi xuất hiện, gồm thứ tự thao tác bất đồng bộ.
- Tạm dùng biện pháp phát hiện mutation trong test/dev theo khả năng runtime, nhưng không coi chúng thay thế test nghiệp vụ.

Không tự ghi toàn bộ dữ liệu đơn hàng hoặc thông tin cá nhân vào log production để truy lỗi; ưu tiên ID không nhạy cảm, tên action và metadata cần thiết theo chính sách bảo mật.

## 7. Tác dụng của `Readonly`, `Object.freeze` và bản sao

Các kỹ thuật sau giải quyết **các tầng vấn đề khác nhau**:

| Kỹ thuật | Bảo vệ gì? | Không tự bảo vệ gì? |
| --- | --- | --- |
| `const binding` | Không cho gán lại tên biến trong scope. | Không ngăn sửa thuộc tính/object lồng nhau. |
| `Readonly<T>` | Type checker hạn chế gán vào các thuộc tính cấp đầu ở nơi dùng type ấy. | Không ngăn mutation runtime; không tự deep-readonly. |
| `readonly T[]` | Type checker hạn chế thao tác mutate qua tham chiếu mảng khai báo readonly. | Không làm các item object sâu bên trong tự bất biến. |
| `Object.freeze(obj)` | Ngăn thay thuộc tính cấp đầu của object tại runtime trong phạm vi được hỗ trợ. | Mặc định **nông**, không freeze object lồng; Map/Set có các hành vi nội bộ riêng. |
| `{ ...obj }` | Object ngoài mới. | Các object/mảng con có thể vẫn là alias. |
| `[...items]` | Mảng ngoài mới. | Các object phần tử vẫn có thể chia sẻ tham chiếu. |
| Snapshot/defensive copy theo schema | Tách dữ liệu cần bảo vệ khỏi object có thể bị sửa sau đó. | Không bảo đảm đồng thời, nhất quán giao dịch hoặc trạng thái ngoài hệ thống. |
| Value object bất biến | Gom bất biến và hành vi trả giá trị mới theo hợp đồng. | Không tự xử lý mọi tương tác với ORM, JSON hay API ngoài. |

### Ví dụ: `Readonly` không phải deep freeze

```ts
type Profile = Readonly<{
  name: string;
  preferences: { theme: "light" | "dark" };
}>;

const profile: Profile = {
  name: "Lan",
  preferences: { theme: "light" },
};

// profile.name = "Mai"; // TypeScript sẽ báo lỗi.
profile.preferences.theme = "dark"; // Vẫn có thể biên dịch.
```

Nếu muốn biểu diễn bất biến sâu hơn ở mức type, cần khai báo nested readonly hoặc dùng một kiểu deep-readonly phù hợp, **kèm nguyên tắc sở hữu và xây dựng object rõ**. Kiểu TypeScript bị xóa ở runtime, nên code JavaScript khác hoặc một alias mutable vẫn có thể sửa cùng object.

### Ví dụ: `Object.freeze` cũng mặc định nông

```ts
const settings = Object.freeze({
  region: "VN",
  shipping: { minOrderVnd: 500_000 },
});

settings.shipping.minOrderVnd = 300_000;
console.log(settings.shipping.minOrderVnd); // 300_000
```

`Object.freeze` ở đây chỉ freeze object ngoài; `shipping` vẫn là object có thể sửa. Với các object như `Date`, `Map` và `Set`, cần hiểu API thay đổi **trạng thái nội bộ**; freeze object ngoài không mặc định chặn `date.setTime(...)` hay `map.set(...)`. Nếu cần một snapshot bất biến thật sự, phải chọn biểu diễn và cơ chế phù hợp với dữ liệu đang quản lý.

## 8. Một lỗi khó hơn: tham chiếu dùng chung qua `await`

JavaScript có thể xen kẽ các tác vụ bất đồng bộ trong cùng tiến trình. Giữa hai đoạn sau một `await`, một callback hoặc request khác có thể thay đổi object dùng chung. Không cần hai luồng CPU chạy đồng thời mới xuất hiện lỗi dạng này.

```ts
type Address = {
  street: string;
  city: string;
};

type OrderDraft = {
  id: string;
  address: Address;
};

async function authorizeAndCreateLabel(
  draft: OrderDraft,
  authorize: (orderId: string) => Promise<void>,
  createLabel: (address: Address) => Promise<void>
): Promise<void> {
  const addressForLabel = draft.address; // Alias, chưa phải snapshot.
  await authorize(draft.id);
  await createLabel(addressForLabel);
}
```

Giả sử sau khi `authorize` bắt đầu, màn hình khác vẫn cho phép sửa `draft.address.city`. Khi `authorize` hoàn tất, `addressForLabel` đã nhìn thấy **thành phố mới**, dù biến được gán trước `await`. Nếu nghiệp vụ yêu cầu giữ **địa chỉ tại thời điểm bắt đầu xác nhận đơn**, đây là lỗi.

### 8.1. Chọn thời điểm quan sát theo hợp đồng

Nếu được xác nhận phải lấy snapshot địa chỉ tại thời điểm bắt đầu:

```ts
async function authorizeAndCreateLabel(
  draft: OrderDraft,
  authorize: (orderId: string) => Promise<void>,
  createLabel: (address: Readonly<Address>) => Promise<void>
): Promise<void> {
  // Address trong ví dụ chỉ có hai chuỗi: copy nông là đủ.
  const addressAtConfirmation = {
    street: draft.address.street,
    city: draft.address.city,
  };
  const orderId = draft.id;

  await authorize(orderId);
  await createLabel(addressAtConfirmation);
}
```

Nếu địa chỉ có trường lồng như `location.coordinates`, phải sao chép/chuẩn hóa đủ các trường để không còn alias mutable liên quan. Đồng thời, đừng giả định rằng `createLabel` không mutate đầu vào chỉ vì chữ ký nhận `Readonly<Address>`; runtime và các module ngoài TypeScript cần được xem xét.

### 8.2. Snapshot không thay thế kiểm soát tính nhất quán

Trong một số nghiệp vụ, **chụp địa chỉ trước thanh toán** có thể đúng. Ở nghiệp vụ khác, địa chỉ phải được **khóa tại lúc chốt đơn** hoặc cần xác nhận phiên bản dữ liệu trước khi tạo nhãn. Nếu người dùng đổi địa chỉ giữa chừng, hệ thống có thể cần:

- Đặt trạng thái `submitted` và không cho sửa trực tiếp nữa.
- Dùng version/optimistic locking để phát hiện thay đổi.
- Lấy dữ liệu từ một bản ghi đơn hàng đã commit.
- Đảm bảo thao tác payment, tạo vận đơn và sự kiện có thứ tự/transaction hoặc cơ chế bù trừ phù hợp.

**Đây là quyết định nghiệp vụ và consistency**, không giải quyết triệt để chỉ bằng `{ ...address }`. Khi refactor, không tự thay thời điểm lấy snapshot mà chưa xác minh contract.

## 9. Khi mutation là chủ đích và nên được giữ

Không có quy tắc rằng mọi thay đổi trạng thái đều phải bị xóa. Một aggregate đơn hàng thường cần chuyển trạng thái theo command:

```ts
type OrderStatus = "draft" | "submitted";

class Order {
  private status: OrderStatus = "draft";

  submit(): void {
    if (this.status !== "draft") {
      throw new Error("Only draft orders can be submitted");
    }
    this.status = "submitted";
  }

  getStatus(): OrderStatus {
    return this.status;
  }
}
```

Ở đây `submit` **có ý định thay đổi state**, tự bảo vệ quy tắc chuyển trạng thái và có tên phù hợp. Vấn đề sẽ khác nếu `getStatus` ngầm gọi `submit`, hoặc một formatter sửa `status` thông qua một object được dùng chung.

Mutation có thể hợp lý khi:

- Một owner rõ ràng chịu trách nhiệm toàn bộ vòng đời đối tượng.
- API **nói rõ** thao tác ghi, có điều kiện trước/sau và xử lý lỗi.
- Các caller biết lúc nào state thay đổi, không phụ thuộc vào một side effect bị giấu.
- Cần mutation vì hiệu năng/khối lượng dữ liệu, đã có đo đạc và giới hạn phạm vi chia sẻ.
- Framework hoặc ORM yêu cầu cơ chế thay đổi trạng thái nhất định; cần bảo vệ invariant và transaction theo contract.

**Không biến mọi mutation thành việc copy toàn bộ cấu trúc lớn**, vì điều đó cũng có chi phí bộ nhớ, tính toán và đồng bộ. Hãy giảm **phạm vi và độ bất ngờ** của mutation trước khi tìm cách cấm toàn bộ.

### Chọn kỹ thuật theo vấn đề đang thấy

| Hiện tượng | Kỹ thuật/hướng thử | Điều kiện kiểm chứng |
| --- | --- | --- |
| Query, formatter, preview sửa input | **Separate Query from Modifier**, tạo kết quả mới | Output giữ đúng; input không bị sửa. |
| Một mảng nguồn bị sort/reverse ở helper chỉ đọc | **Defensive copy** của mảng trước thao tác | Không đổi thứ tự nguồn; item không bị mutate sau đó. |
| Nhiều nơi sửa cùng trường của object | **Encapsulate Variable/Field** và đưa mutation về owner | Caller còn được dùng contract cần thiết, invariant được giữ. |
| Một object có nhiều giai đoạn biến đổi nghĩa | **Split Variable** hoặc mô hình trạng thái rõ | Không mất các bước cập nhật có chủ ý. |
| Trạng thái giá trị cần đại diện bất biến | **Replace Reference with Value** hoặc value object theo ngữ cảnh | Sao chép/so sánh/serialize đúng ngữ nghĩa. |
| Dữ liệu mutable bị chia sẻ qua các request | Tách state theo request, snapshot hoặc immutable boundary | Không rò dữ liệu và không tạo race mới. |
| Mutation hợp lệ ở aggregate | Giữ method ghi có tên rõ và kiểm tra invariant | State transition, transaction và event đúng hợp đồng. |

Không có kỹ thuật nào tự động đúng. Ví dụ **Replace Reference with Value** phù hợp khi dữ liệu mang ý nghĩa giá trị; không nên copy một entity có danh tính và vòng đời độc lập mà không xét ownership.

## 10. Quy trình chẩn đoán thay đổi trạng thái qua alias

```mermaid
flowchart TD
    A["Phát hiện giá trị thay đổi ngoài dự kiến"] --> B["Xác định object/mảng bị đổi"]
    B --> C["Vẽ các alias: ai tạo, ai đọc, ai giữ reference"]
    C --> D["Tìm writer trực tiếp và gián tiếp"]
    D --> E["Đối chiếu hợp đồng owner/reader"]
    E --> F{"Mutation có chủ đích?"}
    F -- "Có" --> G["Đóng gói mutation và test invariant"]
    F -- "Không" --> H["Test input không đổi, tạo output/snapshot riêng"]
    G --> I["Chạy test, xem diff, kiểm tra alias còn sót"]
    H --> I
    I --> J{"Hành vi đúng và không phát sinh tác dụng phụ?"}
    J -- "Không" --> K["Điều tra thêm, sửa hoặc hoàn tác"]
    K --> B
    J -- "Có" --> L["Ghi ranh giới sở hữu và dừng"]
```

Một quy trình thực tế, đủ nhỏ để áp dụng trong code review:

1. **Ghi cụ thể dữ liệu nào bị thay đổi.** Ví dụ “thứ tự `cart.items` đổi sau khi mở preview”, không chỉ “state bị sai”.
2. **Xác định nơi sở hữu dữ liệu.** Ai tạo object? Ai được quyền thay đổi nó? Dữ liệu là snapshot, cache, state UI hay entity?
3. **Liệt kê alias.** Tìm các nơi giữ mảng/object, các shallow copy và các reference được truyền vào method khác.
4. **Tìm mọi phép ghi.** Không chỉ `=` mà cả `sort`, `push`, `splice`, setter, `Map.set`, `Date.set...` và library có mutation.
5. **Xác nhận thời điểm đọc/ghi.** Đặc biệt với callback, event, `await`, cache, singleton hoặc state giữa nhiều request.
6. **Viết test tái hiện.** Kiểm tra trạng thái trước/sau, identity cần giữ, output và những subscriber có liên quan.
7. **Chọn thay đổi nhỏ nhất.** Copy đúng cấp, tạo projection mới, chuyển mutation về command có owner, hoặc dựng snapshot tại ranh giới.
8. **Xác minh lại.** Chạy typecheck/test/integration theo mức rủi ro, đọc diff, kiểm tra không đổi thứ tự I/O, lỗi, dữ liệu lưu trữ hoặc API ngoài.
9. **Dừng khi mục tiêu đạt.** Không cần chuyển toàn dự án sang immutable architecture chỉ để sửa một phép `sort` đang ghi sai mảng.

### Bằng chứng và giới hạn của công cụ

| Bằng chứng | Giúp xác nhận | Không chứng minh được |
| --- | --- | --- |
| `===` giữa hai object | Hai biến đang trỏ cùng object tại thời điểm kiểm tra. | Không xác minh mọi object lồng trong hai cấu trúc. |
| So snapshot trước/sau | Giá trị nào đã thay đổi trong phạm vi test. | Không nhất thiết chỉ ra chính xác câu lệnh tạo lỗi. |
| Readonly type/checker | Những chỗ ghi vi phạm kiểu được phát hiện trong phạm vi type-check. | Không chặn alias mutable hoặc code runtime ngoài kiểm soát. |
| Breakpoint tại writer | Chỗ ghi và call stack của lần chạy đang quan sát. | Không bao phủ mọi nhánh hiếm hoặc đường async chưa được kích hoạt. |
| Test integration | Hành vi qua store, API hoặc persistence trong các kịch bản test. | Không bảo đảm tuyệt đối mọi môi trường và tương tác đồng thời. |
| Số nơi mutate cùng state | Gợi ý rủi ro coupling và ownership thiếu rõ. | Không có ngưỡng số lượng tự động xác định design smell. |

## 11. Liên hệ với các code smell khác

| Smell liên quan | Mutable Data có thể làm gì? | Câu hỏi kiểm chứng |
| --- | --- | --- |
| **Long Method** | Một phương thức dài sửa nhiều biến trung gian khiến khó lần theo trạng thái ở từng bước. | Biến nào là output, biến nào bị sửa qua alias, có thể tách hàm thuần không? |
| **Large Class** | Một lớp lớn vừa sở hữu vừa cho nhiều method sửa state dùng chung. | Những field nào có owner riêng, có cần Extract Class không? |
| **Feature Envy** | Helper ngoại vi đọc và ghi quá nhiều thuộc tính của object khác. | Hành vi có thực sự thuộc object sở hữu dữ liệu, hay là phép tính độc lập? |
| **Duplicate Code** | Quy tắc cập nhật state bị lặp ở nhiều nơi và dần lệch nhau. | Có một invariant chung cần tập trung hay các chính sách độc lập? |
| **Shotgun Surgery** | Đổi một trường làm nhiều writer/reader phải sửa theo. | Có nên đóng gói state và cung cấp một interface ổn định hơn? |
| **Long Parameter List** | Hàm nhận nhiều object mutable và thao tác sửa chúng ngoài ý muốn. | Có thể trả result rõ hơn, hạn chế alias hoặc group dữ liệu đúng nghĩa không? |
| **Data Clumps** | Nhiều thuộc tính trạng thái luôn đi cùng nhau nhưng được mutate rời rạc. | Có một value object hoặc trạng thái hợp lệ chung cần bảo vệ không? |

**Cẩn thận:** tách một *Long Method* bằng cách biến biến tạm thành field của singleton để các method cùng sửa có thể **làm smell Mutable Data nặng hơn**. Refactoring cần xét cả trách nhiệm lẫn luồng dữ liệu, không chỉ giảm chiều dài phương thức.

## 12. Bài tập thực hành: địa chỉ bị sửa từ formatter

Xét một ứng dụng tạo nhãn giao hàng. Hai thành phần cùng giữ địa chỉ đơn:

```ts
type Address = {
  street: string;
  city: string;
  countryCode: "VN" | "SG";
};

type Order = {
  id: string;
  shippingAddress: Address;
};

function formatShippingLabel(address: Address): string {
  address.street = address.street.trim();
  address.city = address.city.trim();
  return address.street + ", " + address.city
    + " (" + address.countryCode + ")";
}

const order: Order = {
  id: "ORD-1",
  shippingAddress: {
    street: " 12 Tran Phu ",
    city: " Da Nang ",
    countryCode: "VN",
  },
};

const formAddress = order.shippingAddress;
const label = formatShippingLabel(order.shippingAddress);
```

**Giả định nghiệp vụ:** formatter chỉ tạo nhãn có khoảng trắng đầu/cuối được trim; địa chỉ trong đơn chưa được chỉnh sửa qua command xác nhận thì vẫn phải giữ **giá trị raw** để người dùng tiếp tục sửa trên form.

### Câu hỏi

1. Có bao nhiêu tham chiếu tới cùng object `Address` được thể hiện rõ trong ví dụ? `order.shippingAddress` và `formAddress` có cùng object không?
2. Những câu lệnh nào làm thay đổi state ngoài dự kiến? `label` có thể đúng dù dữ liệu nguồn sai không?
3. Nếu thay đầu vào bằng `const cloned = { ...order }` rồi gọi `formatShippingLabel(cloned.shippingAddress)`, có giải quyết được lỗi không? Vì sao?
4. Viết lại `formatShippingLabel` sao cho trả chuỗi nhãn giống trước nhưng **không sửa `Address`**.
5. Nếu sau này địa chỉ có `location: { lat, lon }` và formatter chỉnh tọa độ, cách copy nào đủ? Điều gì phải kiểm tra thêm?
6. Nếu business xác nhận cần **chuẩn hóa và lưu** địa chỉ khi người dùng bấm “Xác nhận”, thao tác đó nên nằm trong formatter hay command có tên, test và owner rõ?

### Gợi ý lời giải

`order.shippingAddress` và `formAddress` là hai đường tham chiếu tới **cùng một object**. Hàm `formatShippingLabel` sửa `street` và `city` bằng phép gán thuộc tính. `label` tạo ra đúng nhãn đã trim, nhưng `formAddress.street` đồng thời bị đổi thành `"12 Tran Phu"` dù người dùng chưa xác nhận.

`{ ...order }` là copy nông: `cloned` khác `order`, nhưng `cloned.shippingAddress === order.shippingAddress` vẫn là `true`. Nếu formatter mutate `cloned.shippingAddress`, order gốc vẫn bị thay đổi.

Cách sửa cho formatter:

```ts
type ReadonlyAddress = Readonly<{
  street: string;
  city: string;
  countryCode: "VN" | "SG";
}>;

function formatShippingLabel(address: ReadonlyAddress): string {
  const street = address.street.trim();
  const city = address.city.trim();
  return street + ", " + city + " (" + address.countryCode + ")";
}
```

Các biến `street` và `city` ở đây là **chuỗi mới** sau `trim`; không có phép gán ngược vào object đầu vào. Với type này, TypeScript còn cảnh báo khi code thử gán `address.street = ...` trong phạm vi type-check, nhưng tính không-mutation thực tế vẫn cần test.

```ts
import { expect, it } from "vitest";
import { formatShippingLabel } from "./shipping-label";

it("tạo nhãn nhưng không sửa địa chỉ nguồn", () => {
  const address = {
    street: " 12 Tran Phu ",
    city: " Da Nang ",
    countryCode: "VN" as const,
  };
  const before = { ...address };

  const label = formatShippingLabel(address);

  expect(label).toBe("12 Tran Phu, Da Nang (VN)");
  expect(address).toEqual(before);
});
```

Trong ví dụ test, giả định `formatShippingLabel` được export từ `shipping-label.ts`; đoạn triển khai cần thêm `export` khi đặt trong module thực tế.

Nếu có nested `location` được mutate, copy nông sẽ giữ tham chiếu tọa độ cũ; cần tạo object con mới/ánh xạ từng trường hoặc một cơ chế snapshot đúng schema. Khi business muốn chuẩn hóa dữ liệu **và lưu**, đó là **command thay đổi trạng thái có chủ đích** như `confirmShippingAddress(...)`: kiểm tra quyền, bất biến, transaction và test phù hợp, thay vì để một formatter tự ghi.

### Bài tự kiểm tra nhanh

| Tình huống | Cách nhận định |
| --- | --- |
| `const x = shared; x.value = 2` | Sửa object dùng chung; `const` không ngăn. |
| `const y = { ...shared }; y.nested.value = 2` | Vẫn có thể sửa object con mà `shared` tham chiếu. |
| `const sorted = [...items].sort(compare)` | Không đổi thứ tự mảng `items`, **nếu callback không mutate các item**. |
| `items.map(item => { item.tags.push("x"); return item; })` | Tạo mảng mới nhưng vẫn sửa item của nguồn. |
| `readonly tags: readonly string[]` | Chặn nhiều phép ghi qua type này khi compile; không phải deep freeze ở runtime. |
| `await externalCall(); use(sharedAddress)` | Có thể dùng state mới hơn nếu alias bị thay trong lúc chờ. |
| `order.submit()` đổi `status` sau validate | Mutation có chủ đích nếu thuộc đúng owner và hợp đồng. |

## 13. Checklist khi review thay đổi trạng thái qua tham chiếu dùng chung

1. **Object nào thực sự bị đổi?** Có phân biệt mảng ngoài, phần tử, object lồng và dữ liệu gốc?
2. **Những alias nào cùng nhìn thấy object ấy?** Component, cache, store, callback hay request nào đang giữ reference?
3. **Có phép ghi nào bị che bởi method không?** `sort`, `push`, `Map.set`, `Date.set...`, setter hoặc library?
4. **Hợp đồng của hàm có cho phép ghi không?** Một hàm preview/query có vô tình thay đầu vào?
5. **Ownership của state được xác định chưa?** Ai có quyền thay đổi, ở bước nghiệp vụ nào và cần validate gì?
6. **Bản sao đang dùng sâu đến mức nào?** Spread/copy mảng có còn giữ alias tới nested object không?
7. **`Readonly` và `Object.freeze` được hiểu đúng chưa?** Có phụ thuộc nhầm vào sự bảo vệ sâu hoặc runtime không?
8. **Thời điểm lấy dữ liệu có đúng không?** Có `await`, listener hoặc request đồng thời làm state thay đổi giữa các bước không?
9. **Đã viết test bảo vệ input chưa?** So giá trị trước/sau, kết quả, số lần gọi lặp và identity khi hợp đồng yêu cầu?
10. **Refactoring có thay đổi hành vi được consumer dựa vào không?** Có cần phân biệt sửa bug và thay cấu trúc thuần túy?
11. **Có rủi ro hiệu năng hoặc tương thích không?** Copy dữ liệu lớn, ORM proxy, API public, module state, serialization?
12. **Điều kiện dừng có rõ không?** Đã loại bỏ mutation bất ngờ ở ranh giới cần thiết mà không phải viết lại toàn bộ ứng dụng?

**Kết luận:** Thay đổi trạng thái qua tham chiếu dùng chung gây khó bảo trì không phải vì object có thể sửa, mà vì **một thành phần có thể làm thay đổi dữ liệu mà thành phần khác tưởng là không đổi**. Để chẩn đoán đúng, hãy lần theo **object identity → alias → điểm ghi → reader bị ảnh hưởng → hợp đồng sở hữu**, sau đó dùng test tái hiện và chọn mức sao chép, bao đóng hoặc mutation có chủ đích phù hợp. Cách làm đó làm rõ trách nhiệm, giảm rủi ro lan truyền trạng thái và giữ khả năng thay đổi hệ thống mà không cần cấm mọi mutation.
