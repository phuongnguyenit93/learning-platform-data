# Theo dõi nhiều vị trí có thể sửa cùng một giá trị

> **Chương:** Dữ liệu khả biến (Mutable Data)  
> **Trọng tâm:** Khi kết quả của một phép tính hoặc trạng thái nghiệp vụ có thể bị thay đổi từ nhiều vị trí, người đọc phải tìm tất cả đường ghi — kể cả thay đổi gián tiếp qua tham chiếu, callback, lưu trữ hoặc thao tác bất đồng bộ. Bài học hướng dẫn xác minh nguyên nhân, đặt ranh giới sở hữu và chọn refactoring phù hợp thay vì cấm mọi dạng mutation.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **gán lại biến**, **sửa nội dung object**, **thay đổi thông qua alias** và **thay đổi dữ liệu dùng chung ngoài tiến trình**.
2. Lập bản đồ các vị trí **đọc – ghi – truyền tham chiếu** của một giá trị, kể cả khi lệnh sửa nằm trong helper, callback, setter, event handler hoặc một luồng xử lý khác.
3. Nhận ra rủi ro của nhiều nơi cùng ghi: **mất bất biến**, cập nhật một phần, dữ liệu suy ra bị lệch, ảnh hưởng ngầm đến caller, **lost update** và thứ tự thực thi khó dự đoán.
4. Phân biệt **Mutable Data** với Long Method, Large Class, Feature Envy, Shotgun Surgery và những tình huống mutation cục bộ vẫn hoàn toàn hợp lý.
5. Dùng bằng chứng từ contract, luồng dữ liệu, test, lịch sử lỗi và đặc tính chạy đồng thời để chọn **Encapsulate Variable**, **Encapsulate Collection**, **Separate Query from Modifier**, immutable snapshot, **Change Reference to Value** hoặc transaction/versioning khi thích hợp.

## 1. Dữ liệu khả biến trở thành code smell khi nào?

**Mutable data** là dữ liệu có thể bị thay đổi sau khi được tạo. Bản thân sự thay đổi không phải lỗi: bộ đếm trong vòng lặp, cache có quyền sở hữu rõ, entity cập nhật trạng thái qua API nghiệp vụ hoặc transaction trong database đều có thể là thiết kế hợp lý.

Rủi ro xuất hiện khi một giá trị quan trọng có **nhiều đường sửa mà người sử dụng không nhìn thấy hoặc không kiểm soát được**, buộc người bảo trì phải nhớ toàn bộ lịch sử tương tác mới xác định giá trị tại một thời điểm.

~~~typescript
type CartLine = {
  sku: string;
  unitPriceVnd: number;
  quantity: number;
};

const lines: CartLine[] = [
  { sku: "BOOK-1", unitPriceVnd: 100_000, quantity: 1 }
];

const checkoutLines = lines;
checkoutLines[0].quantity = 2;

// lines[0].quantity cũng đã là 2.
~~~

**checkoutLines** và **lines** cùng tham chiếu tới một mảng và cùng object bên trong. Không có lệnh gán nào trực tiếp vào **lines[0]** ở dòng sửa, nhưng giá trị đọc qua **lines** đã thay đổi.

Một cảnh báo thiết kế thực dụng là: **“Muốn biết vì sao trường này có giá trị hiện tại, tôi phải tìm và kiểm tra bao nhiêu nơi có quyền sửa nó?”**

### 1.1. Ba câu hỏi quan trọng hơn số lần dùng **let**

| Câu hỏi | Vì sao quan trọng? | Dấu hiệu cần xem |
| --- | --- | --- |
| **Ai sở hữu dữ liệu?** | Cần một ranh giới quyết định giá trị hợp lệ và lúc được phép thay đổi. | Field public mutable, object truyền xuyên nhiều tầng, cache toàn cục. |
| **Ai có thể ghi?** | Mọi đường ghi phải tuân cùng bất biến và thứ tự nghiệp vụ. | Setter mở, mutation trực tiếp qua nested object, listener, plugin. |
| **Ai phụ thuộc vào giá trị?** | Thay đổi có thể ảnh hưởng những nơi giữ cùng tham chiếu hoặc đọc lại về sau. | UI, báo giá, lưu database, tác vụ nền, sự kiện. |

Nếu nhiều thành phần **chỉ đọc** một giá trị không đổi, đây không phải “nhiều nơi sửa”. Nếu nhiều thao tác **ghi thông qua một API được kiểm soát**, rủi ro có thể đã được giảm đáng kể ngay cả khi entity vẫn mutable.

### 1.2. Phân biệt mutation với gán lại biến

~~~typescript
let currentCart = { totalVnd: 100_000 };
const originalCart = currentCart;

currentCart = { totalVnd: 200_000 }; // Gán lại binding currentCart.
// originalCart.totalVnd vẫn là 100_000.

originalCart.totalVnd = 300_000;     // Sửa object cũ.
// originalCart.totalVnd là 300_000.
// currentCart.totalVnd vẫn là 200_000.
~~~

**Gán lại một biến** làm biến trỏ đến giá trị/đối tượng khác; **sửa field của object** thay đổi trạng thái mà mọi alias của object đó cùng quan sát. Trong JavaScript/TypeScript, kiểu nguyên thủy như **number**, **string**, **boolean** không bị sửa “bên trong”; các thao tác tạo ra giá trị mới rồi gán lại. Với object/array, nhiều biến có thể cùng giữ một tham chiếu.

Không nên kết luận một method “thuần” chỉ vì nó không gán lại tham số: **method vẫn có thể sửa object được truyền vào**.

## 2. Các hình thức thay đổi gián tiếp dễ bị bỏ sót

### 2.1. Alias của cùng object

~~~typescript
const order = {
  customer: { name: "An", address: { city: "Da Nang" } }
};

const customer = order.customer;
customer.address.city = "Hue";

// order.customer.address.city cũng là "Hue".
~~~

Đường ghi trực tiếp nằm ở **customer.address.city**, nhưng người đọc đoạn **order.customer.address.city** có thể không thấy có hàm nào đang sửa **order**. Khi lần theo dữ liệu, cần xác định **identity của object** được chia sẻ, không chỉ tìm một tên biến.

### 2.2. Spread và copy nông không cắt mọi liên kết

~~~typescript
const original = {
  id: "ord-1",
  destination: { countryCode: "VN", city: "Ha Noi" }
};

const copy = { ...original };
copy.id = "ord-2";
copy.destination.city = "Da Nang";

// original.id vẫn là "ord-1".
// original.destination.city đã thành "Da Nang".
~~~

**{...original}** tạo object ngoài mới, nhưng **destination** vẫn là object con được chia sẻ. Tương tự, **[...items]** tạo mảng mới nhưng không tự clone từng phần tử object.

### 2.3. **const** không làm object bất biến

~~~typescript
const settings = { retry: { attempts: 3 } };
settings.retry.attempts = 5; // Hợp lệ.
~~~

**const** chỉ ngăn gán lại binding **settings**. Nó không ngăn sửa trường bên trong object.

### 2.4. **Readonly** là giới hạn ở bước kiểm tra kiểu

~~~typescript
type ReadonlyOrder = Readonly<{
  id: string;
  tags: string[];
}>;

const order: ReadonlyOrder = {
  id: "ord-1",
  tags: ["priority"]
};

// order.id = "ord-2"; // TypeScript báo lỗi gán lại id.
order.tags.push("gift"); // Mảng lồng vẫn có thể sửa.
~~~

**Readonly** ở đây là **nông**. Kể cả cấu trúc **DeepReadonly** do thư viện/type utility cung cấp, ràng buộc kiểu không thay thế việc xác thực và kiểm soát thay đổi tại runtime; mã JavaScript, ép kiểu, reflection hoặc API khác có thể bỏ qua giới hạn tĩnh.

### 2.5. Getter, setter và phương thức có thể che đường ghi

~~~typescript
class Account {
  private balanceVnd = 0;

  set balance(valueVnd: number) {
    this.balanceVnd = valueVnd;
  }

  get balance(): number {
    return this.balanceVnd;
  }
}
~~~

Phép gán **account.balance = 10_000** thực chất gọi setter. Nếu setter công khai và không kiểm soát bất biến, bất kỳ caller nào cũng có thể tạo số dư không hợp lệ. Tìm kiếm chỉ các lệnh **balanceVnd = ...** trong class sẽ không cho thấy tất cả **đường kích hoạt ghi** ở nơi khác.

### 2.6. Những nguồn sửa khó thấy hơn

| Đường thay đổi | Ví dụ | Cần kiểm tra |
| --- | --- | --- |
| **Helper nhận object mutable** | **normalizeInput(order)** sửa field của order. | Contract có nói helper sửa input không? Caller giữ alias nào? |
| **Callback/listener** | **onChange(state => state.count++)**. | Ai đăng ký và gọi callback, khi nào callback chạy? |
| **Closure** | Nhiều hàm cùng sửa **let cacheValue** trong một factory. | Những hàm nào có quyền giữ và sửa cùng biến đóng? |
| **State store/framework** | Action, reducer, middleware, effect hoặc setter của store. | Đường nào có thể cập nhật cùng key, tính bất biến của state được đảm bảo ra sao? |
| **ORM/tracked entity** | Object đọc từ Unit of Work được thay đổi rồi flush. | Có dirty checking, identity map, cascade hoặc hook nào ghi DB? |
| **Cache/Map/Set** | **cache.get(id).status = ...**, **map.set(key, value)**. | Giá trị trả về có phải tham chiếu mutable? Cache có shared scope? |
| **Plugin/event handler** | Handler chỉnh shared context hoặc cập nhật bản ghi. | Những consumer nào có quyền gọi và ghi, kể cả ngoài repo? |
| **Database/shared storage** | Hai service ghi cùng hàng hoặc cùng khóa. | Transaction, optimistic lock, retry và phiên bản dữ liệu. |

Không phải mọi trường hợp đều cần cách sửa giống nhau. Trước tiên phải **xác định đối tượng và phạm vi chia sẻ**: cùng object trong một tiến trình, cùng file, cùng cache, cùng hàng database hay cùng một thông điệp lưu trữ.

## 3. Theo dõi một giá trị theo đường **đọc – ghi – alias – hiệu lực**

Với dữ liệu phức tạp, thay vì hỏi “Ai gọi method này?”, hãy hỏi:

1. **Giá trị được tạo từ đâu?** Input API, constructor, database, cache, file hay một phép tính?
2. **Những tên/tham chiếu nào cùng trỏ đến nó?** Có object copy nông, trường nested, array element, closure hoặc identity map không?
3. **Có những đường ghi nào?** Gán field, **push/splice/sort**, method mutable, setter, callback, ORM flush hay cập nhật database?
4. **Điều kiện nào cho phép ghi?** Status, role, transaction, kiểm tra số dư, điều kiện thời gian và luật nghiệp vụ?
5. **Ai đọc sau khi ghi?** Hàm tính toán, UI, log, serializer, event publisher hoặc tác vụ nền?
6. **Ai quyết định thứ tự?** Luồng gọi đồng bộ, **await**, queue, retry, request khác hay hệ thống khác?

### 3.1. Phân biệt định nghĩa, lần sửa và lần đọc

~~~typescript
const cart = {
  lines: [{ sku: "BOOK-1", quantity: 1, unitPriceVnd: 100_000 }]
};
const currentLines = cart.lines;            // Tạo alias.
const firstLine = currentLines[0];          // Alias object dòng hàng.
firstLine.quantity = 3;                     // Ghi thông qua alias.
const quantity = cart.lines[0].quantity;    // Đọc: 3.
~~~

Bảng truy vết:

| Bước | Vị trí | Loại | Cùng dữ liệu gốc? | Hậu quả |
| --- | --- | --- | --- | --- |
| 1 | **cart.lines** | Khởi tạo mảng và object dòng hàng. | Nguồn. | quantity = 1. |
| 2 | **currentLines = cart.lines** | Tạo alias cho mảng. | Có. | Không copy. |
| 3 | **firstLine = currentLines[0]** | Tạo alias cho object. | Có. | Không copy. |
| 4 | **firstLine.quantity = 3** | Ghi field. | Có. | Thay đổi object quan sát qua cart. |
| 5 | **cart.lines[0].quantity** | Đọc field. | Có. | Đọc 3. |

Khi debug, lần theo **object identity** và quan hệ tham chiếu; việc tìm kiếm chuỗi **cart.lines[0].quantity =** sẽ không tìm thấy lệnh ghi ở bước 4.

### 3.2. Vẽ đường sở hữu và tác động

~~~mermaid
flowchart LR
    A["CartState.lines\nMảng + CartLine object"] --> B["Catalog UI\naddLineFromCatalog"]
    A --> C["Mobile sync\nsetQuantityFromMobile"]
    A --> D["Import job\nreplaceLinesFromImport"]
    A --> E["Checkout\nquoteCart"]
    A --> F["Preview component\ngiữ alias lines"]
    B -- "ghi" --> A
    C -- "ghi" --> A
    D -- "ghi" --> A
    E -- "đọc" --> A
    F -- "đọc qua alias" --> A
~~~

Trong sơ đồ, cùng một object mảng có thể đến từ nhiều nguồn. Những đường **đọc** tự chúng không làm dữ liệu sai; rủi ro là **ba đường ghi** có thể không dùng cùng validation và một preview giữ alias có thể chứng kiến thay đổi sau khi tưởng rằng đã chốt dữ liệu.

### 3.3. Bảng kiểm kê những đường ghi (write-site inventory)

| Vị trí | Dữ liệu bị sửa | Điều kiện trước khi sửa | Bất biến cần giữ | Bên đọc chịu tác động |
| --- | --- | --- | --- | --- |
| Catalog add | **cart.lines.push(...)** | Giỏ còn OPEN. | Dòng có SKU và quantity hợp lệ. | Checkout, preview, serializer. |
| Mobile quantity | **line.quantity = ...** | Giỏ OPEN, SKU tồn tại. | Quantity hợp lệ, tổng tiền tính đúng. | Checkout và tất cả alias của line. |
| Import replace | **lines.splice(...)** | Giỏ OPEN. | Cấu trúc toàn mảng hợp lệ. | Preview giữ tham chiếu mảng. |
| Checkout status | **cart.status = ...** | Giỏ OPEN, đủ điều kiện. | Giỏ đã chốt không được sửa trái phép. | Catalog, mobile, persistence. |

Bảng này là **giả thuyết ban đầu** cần được đối chiếu với code và yêu cầu thực tế. Một bảng đầy đủ cũng phải ghi những đường ghi phát sinh từ ORM, cache, listener và tiến trình khác nếu có.

## 4. Ví dụ xuyên suốt: giỏ hàng có nhiều vị trí được phép sửa

Giả sử một hệ thống bán sản phẩm học tập có ba đường cập nhật giỏ: giao diện danh mục thêm sản phẩm, ứng dụng di động đổi số lượng và tác vụ đồng bộ thay toàn bộ dòng hàng.

Để tập trung vào ranh giới mutable, bài sử dụng **hợp đồng minh họa**:

- Giỏ có trạng thái **OPEN** hoặc **CHECKED_OUT**; chỉ OPEN được đổi dòng hàng.
- Mỗi dòng có SKU, đơn giá VND và số lượng; với các ví dụ đối chiếu, dữ liệu đầu vào đã hợp lệ, SKU không trùng trong một giỏ.
- Tổng tiền hàng là tổng **unitPriceVnd × quantity**, không bao gồm thuế/phí/giảm giá.
- **Thao tác nhập toàn bộ** giữ các dòng cùng thứ tự đã được gửi.
- Không cho các đường cập nhật làm thay đổi những dòng của giỏ đã CHECKED_OUT.
- Đoạn mã chỉ quản lý state **trong bộ nhớ**, chưa triển khai persistence hay bảo vệ cập nhật đồng thời từ nhiều request.

Những giả định trên là ví dụ học thuật, **không phải quy tắc mặc định của mọi hệ thống giỏ hàng**. Điều kiện số lượng âm, giá quá lớn, SKU trùng, quyền truy cập và snapshot giá bán cần đặc tả riêng.

### 4.1. Trước refactoring: các hàm độc lập đều nhận object mutable

~~~typescript
type CartStatus = "OPEN" | "CHECKED_OUT";

type CartLine = {
  sku: string;
  unitPriceVnd: number;
  quantity: number;
};

type CartState = {
  status: CartStatus;
  lines: CartLine[];
};

function addLineFromCatalog(
  cart: CartState,
  line: CartLine
): void {
  if (cart.status !== "OPEN") {
    throw new Error("Cart is not open");
  }

  cart.lines.push({ ...line });
}

function setQuantityFromMobile(
  cart: CartState,
  sku: string,
  quantity: number
): void {
  if (cart.status !== "OPEN") {
    throw new Error("Cart is not open");
  }

  const line = cart.lines.find(item => item.sku === sku);
  if (!line) throw new Error("Unknown SKU");
  line.quantity = quantity;
}

function replaceLinesFromImport(
  cart: CartState,
  lines: readonly CartLine[]
): void {
  if (cart.status !== "OPEN") {
    throw new Error("Cart is not open");
  }

  cart.lines.splice(
    0,
    cart.lines.length,
    ...lines.map(line => ({ ...line }))
  );
}

function quoteSubtotalVnd(cart: CartState): number {
  return cart.lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
}
~~~

Ba đường ghi này **chưa nhất thiết có bug** với input hợp lệ: chúng đều kiểm tra OPEN và giữ đúng phép tính. Vấn đề thiết kế tiềm ẩn là:

1. Bất kỳ caller nào có **CartState** cũng có thể gọi **cart.lines.push(...)**, **cart.lines[0].quantity = ...** hoặc **cart.status = ...** mà không đi qua các hàm trên.
2. Quy tắc OPEN bị lặp ở ba hàm; nếu thêm trạng thái LOCKED hoặc quyền cập nhật, người sửa phải kiểm tra nhiều nơi.
3. Người đọc **quoteSubtotalVnd** không biết có bao nhiêu vị trí có thể sửa lines ở giữa hai lần gọi.
4. **replaceLinesFromImport** giữ nguyên identity của mảng bằng **splice**; một nơi nắm alias **cart.lines** sẽ thấy nội dung mới. Nếu đổi sang **cart.lines = newLines** thì alias cũ lại giữ mảng cũ — đây là thay đổi hành vi tham chiếu cần kiểm tra.
5. Nếu quyền sửa phát tán sang những module khác, nhiều bên có thể áp validation khác nhau và gây bất biến không nhất quán.

**Tại sao không xóa mọi mutation ngay?** Một giỏ mutable có ranh giới rõ vẫn có thể dễ hiểu, tiết kiệm copy và phù hợp với entity đang giữ vòng đời. Mục tiêu trước tiên là **một nơi sở hữu quy tắc sửa**, không phải buộc mọi thao tác phải trả về object mới.

### 4.2. Một đường sửa không qua API gây lỗi khó thấy

~~~typescript
const cart: CartState = {
  status: "OPEN",
  lines: [{ sku: "BOOK-1", unitPriceVnd: 100_000, quantity: 1 }]
};

const previewLines = cart.lines;
const previewFirstLine = previewLines[0];

// Một màn hình khác giữ tham chiếu và sửa trực tiếp:
previewFirstLine.quantity = 10;

// Checkout tính 1.000.000 VND, dù chưa gọi setQuantityFromMobile.
const subtotalVnd = quoteSubtotalVnd(cart);
~~~

Ở đây chức năng báo giá hoàn toàn đúng với **trạng thái nó nhận**, nhưng nguồn thay đổi quantity bị che bởi alias. Nếu một lỗi sản phẩm báo “giỏ tự tăng số lượng”, **đọc một mình quoteSubtotalVnd không đủ** để tìm nguyên nhân.

### 4.3. Xác định ranh giới sở hữu trước khi tạo class

Giả thuyết refactor: giỏ cần một **chủ sở hữu duy nhất của lines và status**; mọi thao tác thay đổi phải qua API mang tên nghiệp vụ, còn người đọc nhận **snapshot** thay vì tham chiếu mutable nội bộ.

Đây là cơ sở cân nhắc **Encapsulate Collection** và **Encapsulate Variable**, không nhất thiết là cơ sở tách thêm một lớp service cho mỗi thao tác.

### 4.4. Sau: class sở hữu mutation, caller nhận bản sao để đọc

~~~typescript
class ShoppingCart {
  private status: CartStatus = "OPEN";
  private readonly lines: CartLine[] = [];

  addLine(line: CartLine): void {
    this.ensureOpen();
    this.lines.push({ ...line });
  }

  setQuantity(sku: string, quantity: number): void {
    this.ensureOpen();
    const line = this.lines.find(item => item.sku === sku);
    if (!line) throw new Error("Unknown SKU");
    line.quantity = quantity;
  }

  replaceLines(lines: readonly CartLine[]): void {
    this.ensureOpen();
    this.lines.splice(
      0,
      this.lines.length,
      ...lines.map(line => ({ ...line }))
    );
  }

  checkout(): void {
    this.ensureOpen();
    this.status = "CHECKED_OUT";
  }

  subtotalVnd(): number {
    return this.lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );
  }

  getStatus(): CartStatus {
    return this.status;
  }

  getLinesSnapshot(): ReadonlyArray<Readonly<CartLine>> {
    return this.lines.map(line => ({ ...line }));
  }

  private ensureOpen(): void {
    if (this.status !== "OPEN") {
      throw new Error("Cart is not open");
    }
  }
}
~~~

Trong phạm vi **CartLine chỉ chứa trường nguyên thủy**, **map(line => ({...line}))** tạo mảng và từng object dòng hàng mới, nên caller không nhận cùng tham chiếu nội bộ. Return type **ReadonlyArray<Readonly<CartLine>>** còn giúp TypeScript phát hiện thao tác sửa trên bản snapshot; bản sao mới là phần bảo vệ runtime đối với object bên trong, không phải chỉ nhờ chữ **Readonly**.

**So sánh trước/sau:**

| Khía cạnh | CartState public | ShoppingCart |
| --- | --- | --- |
| Ai được phép sửa dòng hàng? | Bất kỳ bên nào giữ tham chiếu tới cart/lines. | Theo API công khai **addLine**, **setQuantity**, **replaceLines**; field lines không được lộ qua API chuẩn. |
| Điều kiện OPEN | Lặp trong các helper. | Tập trung ở **ensureOpen**. |
| Cách truyền dữ liệu đọc | Có thể truyền mảng/object nội bộ. | **getLinesSnapshot** tạo bản sao cho consumer. |
| Tính subtotal | Từ lines hiện tại. | Vẫn từ lines hiện tại, cùng công thức. |
| Cập nhật đã CHECKED_OUT | Helper có guard, nhưng caller trực tiếp có thể bỏ qua. | API mutation có guard; tránh lộ setter trạng thái công khai. |
| Mức thay đổi cấu trúc | Hàm rời và public state. | Một entity/state owner với phương thức mang ý nghĩa. |

Không có ràng buộc bảo mật tuyệt đối ở đây: JavaScript runtime và các API phản chiếu/ép kiểu có giới hạn, đồng thời code trong cùng tiến trình vẫn có thể cố tình vượt encapsulation. Với các caller sử dụng hợp đồng công khai, thiết kế đã giảm đáng kể những **đường ghi không có chủ sở hữu**.

### 4.5. Chọn vị trí xử lý validation

Đoạn code sau refactor **chưa thêm điều kiện quantity dương và SKU không trùng**, vì mục đích bước này là bảo toàn hành vi của các đường cập nhật hợp lệ trong ví dụ.

Nếu sản phẩm xác nhận:

- **quantity** phải là số nguyên dương;
- **unitPriceVnd** phải là số nguyên hữu hạn, không âm và nằm trong giới hạn;
- một SKU chỉ có một dòng trong giỏ;
- giỏ CHECKED_OUT không nhận cập nhật;

thì nên bổ sung validation **tại ranh giới nhập và/hoặc owner**, với test và chính sách xử lý lỗi rõ. Đó có thể là **thay đổi hành vi** đối với những input mà code cũ nhận, nên không âm thầm gộp vào cùng một PR chỉ mang nhãn “refactor”.

Nếu yêu cầu cần tổng hợp các dòng SKU trùng thay vì từ chối, cách thiết kế **addLine** cũng phải theo quy tắc đã xác nhận. Tên method cần phản ánh hành vi thực.

## 5. Kiểm chứng refactor qua test trạng thái và alias

### 5.1. Test bảo toàn hành vi của những đường sử dụng hợp lệ

Ví dụ Jest/Vitest sau giả định các kiểu, helper và **ShoppingCart** ở mục 4 có trong phạm vi import:

~~~typescript
describe("cart mutation ownership", () => {
  const book: CartLine = {
    sku: "BOOK-1",
    unitPriceVnd: 100_000,
    quantity: 1
  };
  const video: CartLine = {
    sku: "VIDEO-1",
    unitPriceVnd: 50_000,
    quantity: 2
  };

  it("preserves totals for the same supported operations", () => {
    const before: CartState = {
      status: "OPEN",
      lines: []
    };
    const after = new ShoppingCart();

    addLineFromCatalog(before, book);
    after.addLine(book);
    addLineFromCatalog(before, video);
    after.addLine(video);

    expect(quoteSubtotalVnd(before)).toBe(200_000);
    expect(after.subtotalVnd()).toBe(200_000);

    setQuantityFromMobile(before, "BOOK-1", 3);
    after.setQuantity("BOOK-1", 3);

    expect(quoteSubtotalVnd(before)).toBe(400_000);
    expect(after.subtotalVnd()).toBe(400_000);

    const replacement = [
      { sku: "BOOK-1", unitPriceVnd: 100_000, quantity: 2 }
    ];
    replaceLinesFromImport(before, replacement);
    after.replaceLines(replacement);

    expect(quoteSubtotalVnd(before)).toBe(200_000);
    expect(after.subtotalVnd()).toBe(200_000);
  });

  it("does not let a returned snapshot modify internal lines", () => {
    const cart = new ShoppingCart();
    cart.addLine(book);

    const snapshot = cart.getLinesSnapshot();
    // Chuyển kiểu chỉ để mô phỏng consumer JS hoặc ép kiểu bỏ qua
    // giới hạn Readonly ở compile time.
    (snapshot[0] as CartLine).quantity = 99;

    expect(cart.subtotalVnd()).toBe(100_000);
    expect(cart.getLinesSnapshot()[0].quantity).toBe(1);
  });

  it("rejects writes after checkout via public methods", () => {
    const cart = new ShoppingCart();
    cart.addLine(book);
    cart.checkout();

    expect(() => cart.setQuantity("BOOK-1", 2))
      .toThrow("Cart is not open");
    expect(() => cart.addLine(video))
      .toThrow("Cart is not open");
    expect(cart.subtotalVnd()).toBe(100_000);
  });
});
~~~

Test đầu tiên so sánh kết quả trong **phạm vi input hợp lệ đã định nghĩa**. Nó không chứng minh tính tương đương cho mọi tổ hợp input, đặc biệt nếu sau này thêm validation mới. Test snapshot mô phỏng consumer cố ý sửa **bản sao**; việc giả lập ép kiểu phục vụ chứng minh ranh giới runtime, không khuyến khích dùng **as** để vượt giới hạn trong code sản phẩm.

### 5.2. Test một trường hợp “bị ảnh hưởng ngoài ý muốn”

~~~typescript
const cart = new ShoppingCart();
cart.addLine({
  sku: "BOOK-1",
  unitPriceVnd: 100_000,
  quantity: 1
});

const snapshot = cart.getLinesSnapshot();
cart.setQuantity("BOOK-1", 5);

// Snapshot là dữ liệu tại lúc lấy, không tự thay đổi.
expect(snapshot[0].quantity).toBe(1);
// Dữ liệu hiện hành vẫn phản ánh thao tác hợp lệ qua owner.
expect(cart.getLinesSnapshot()[0].quantity).toBe(5);
~~~

Cần phân biệt hai yêu cầu:

- **Snapshot bất biến về mặt ý nghĩa:** dùng để giữ dữ liệu đã chốt tại một thời điểm.
- **Live view:** cần luôn phản ánh trạng thái hiện hành, có thể triển khai bằng subscription/store có contract rõ.

Không tự động thay mọi live view bằng snapshot: UI có thể cần được cập nhật khi state đổi. Điều quan trọng là contract đọc phải **nói rõ giá trị đó là ảnh chụp hay tham chiếu sống**, và consumer không được sửa ngoài ranh giới cho phép.

### 5.3. Kiểm thử chỉ có một writer chưa đủ

Một test chỉ gọi **ShoppingCart.setQuantity** không tìm được code trong module khác vẫn thao tác trực tiếp trên một **CartState** cũ hoặc cache cùng object. Ngoài unit test, cần:

- Rà caller đang tạo hoặc giữ tham chiếu tới cấu trúc cũ.
- Kiểm tra mọi đường import, đồng bộ, API, job và event handler.
- Tìm các phép gán trực tiếp và method mutate mảng/object.
- Test integration cho serialization, dữ liệu persist và cách cập nhật UI nếu có.
- Xác minh không còn cửa ghi qua getter trả về object mutable nội bộ.

Chỉ khi nắm **phạm vi các đường ghi**, ta mới có thể đánh giá việc đóng gói đã giải quyết nguyên nhân hay chưa.

## 6. Mutation cục bộ có thể là thiết kế đơn giản nhất

Không nên biến bài học này thành quy tắc “mọi **let** và **push** đều sai”.

~~~typescript
function sumQuantities(
  lines: readonly Readonly<CartLine>[]
): number {
  let sum = 0;

  for (const line of lines) {
    sum += line.quantity;
  }

  return sum;
}
~~~

Ở đây **sum** là biến tích lũy nằm trong một hàm nhỏ, chỉ một đường ghi rõ ràng trong vòng lặp, không được chia sẻ ra ngoài. Việc thay bằng **reduce** có thể phù hợp phong cách code, nhưng không tự làm nó đúng hơn.

### 6.1. Heuristic phân biệt mutation có kiểm soát

| Tình huống | Mức rủi ro thường gặp | Vì sao |
| --- | --- | --- |
| Một biến tích lũy trong hàm thuần nhỏ. | Thấp nếu rõ luồng. | Vòng đời ngắn, không alias, ít nơi ghi. |
| Entity mutable qua API giữ invariant. | Có thể chấp nhận. | Có ranh giới sở hữu và test bảo vệ trạng thái. |
| Mutable DTO truyền qua nhiều hàm và module. | Cần điều tra. | Caller có thể sửa ngoài dự đoán; contract không rõ. |
| Shared cache chứa object mutable trả thẳng cho caller. | Cao hơn. | Một caller có thể đổi dữ liệu mà mọi reader cùng thấy. |
| Global mutable state nhiều request cùng chạm. | Cao nếu thiếu kiểm soát. | Khó suy luận thứ tự và lifecycle; có thể có race/lost update. |
| Cùng hàng database được nhiều worker cập nhật. | Cần transaction/concurrency policy. | Đóng gói object trong tiến trình không đảm bảo nhất quán liên tiến trình. |

Đánh giá còn phụ thuộc tác động của lỗi, tần suất thay đổi, quyền truy cập và cơ chế kiểm tra. Không có một chỉ số “số lần gán tối đa” phù hợp mọi hệ thống.

## 7. Dùng value object và dữ liệu bất biến khi mối quan hệ cần được bảo vệ

Khi nhiều nơi sửa cùng các trường có **bất biến liên kết**, một **value object bất biến** hoặc một hàm trả giá trị mới có thể làm giảm trạng thái trung gian không hợp lệ.

Ví dụ **TimeInterval** với điều kiện **startMs < endMs**:

~~~typescript
type TimeInterval = Readonly<{
  startMs: number;
  endMs: number;
}>;

function createTimeInterval(
  startMs: number,
  endMs: number
): TimeInterval {
  if (!Number.isFinite(startMs) || !Number.isFinite(endMs)) {
    throw new Error("Time must be finite");
  }
  if (startMs >= endMs) {
    throw new Error("Start must precede end");
  }
  return Object.freeze({ startMs, endMs });
}

function moveInterval(
  interval: TimeInterval,
  offsetMs: number
): TimeInterval {
  if (!Number.isFinite(offsetMs)) {
    throw new Error("Offset must be finite");
  }
  return createTimeInterval(
    interval.startMs + offsetMs,
    interval.endMs + offsetMs
  );
}
~~~

Thay vì cho nhiều hàm sửa riêng **startMs** rồi **endMs**, hàm tạo giá trị kiểm tra **cả cặp** trước khi công bố kết quả mới. **Object.freeze** trong ví dụ là đủ cho hai trường number ở mức top-level; với object lồng nhau cần biện pháp khác.

Tuy nhiên, việc tạo immutable value mới không tự giải quyết vấn đề **ai được thay reference tới interval**. Nếu nhiều request cùng ghi **booking.interval = newInterval**, vẫn cần kiểm soát quyền sở hữu và cập nhật đồng thời.

### 7.1. Mutable entity và immutable value không đối lập tuyệt đối

Một **Booking** có thể mutable qua **reschedule(newInterval)**, trong khi **TimeInterval** là value object bất biến. Entity sở hữu chuyển trạng thái; value object bảo đảm mỗi khoảng thời gian hợp lệ.

Đây thường là cách cân bằng: **giữ mutation ở ranh giới có ý nghĩa**, sử dụng giá trị bất biến cho những phần cần truyền/chia sẻ an toàn.

### 7.2. Copy có giá, và không phải đối tượng nào cũng clone đơn giản

- Clone dữ liệu lớn trên mỗi lần cập nhật có thể tốn CPU/bộ nhớ.
- **{...object}** và **[...array]** chỉ copy nông.
- **Object.freeze** mặc định cũng không đóng băng sâu object lồng.
- Một cấu trúc có **Date, Map, Set, class instance, file handle, function** hoặc quan hệ tham chiếu phức tạp cần cách copy/serialization phù hợp; không tự cho rằng **JSON.parse(JSON.stringify(...))** giữ nguyên mọi kiểu và ngữ nghĩa.
- Một bản snapshot đã chốt có thể cần lưu **phiên bản dữ liệu/định danh** và chính sách đọc lại, không chỉ clone object ở RAM.

**KISS** không có nghĩa clone tất cả; giải pháp phải phù hợp với mức chia sẻ, bất biến và tải thực tế.

## 8. Cập nhật bất đồng bộ: nhiều đường ghi không cần nhiều thread vẫn có thể mất dữ liệu

JavaScript thường chạy code của một event loop theo từng đoạn đồng bộ, nhưng các tác vụ **async** có thể xen kẽ trước và sau **await**.

~~~typescript
const state = { count: 0 };

async function incrementWithPause(): Promise<void> {
  const current = state.count;
  await Promise.resolve();
  state.count = current + 1;
}

await Promise.all([
  incrementWithPause(),
  incrementWithPause()
]);

// Trong đoạn này, cả hai lần gọi đã đọc 0 trước await.
// Cả hai cùng ghi 1, nên state.count là 1 chứ không phải 2.
~~~

Đây là một **lost update**: hai thao tác đọc cùng giá trị cũ rồi ghi đè kết quả của nhau. Không cần nhiều thread để thấy hiện tượng này; chỉ cần một điểm **nhường quyền thực thi** ở giữa đọc và ghi.

### 8.1. Thứ tự thao tác là một phần hành vi

Với một thao tác kiểu:

~~~text
read available
if enough -> await external check
write available - quantity
~~~

Hai request có thể cùng thấy “đủ hàng” trước khi bước **await** hoàn thành. Nếu không có biện pháp đảm bảo atomicity, số lượng có thể bị trừ sai hoặc trạng thái bị ghi đè.

**Không thể sửa chỉ bằng cách đưa lệnh ghi vào một method tên đẹp** nếu nhiều request vẫn đồng thời đọc–sửa–ghi. Cần xử lý đúng ở mức phạm vi chia sẻ thực tế: đồng bộ hóa trong một tiến trình nếu phù hợp, queue/actor theo key, thao tác atomic tại storage, hoặc transaction/versioning.

### 8.2. Trong database: dùng transaction hoặc kiểm tra phiên bản khi cần

Giả sử hai service tải cùng bản ghi giỏ **version = 5**, mỗi service sửa một dòng rồi lưu toàn bộ. Nếu cả hai ghi bản ghi mà không kiểm tra version, cập nhật sau có thể ghi đè cập nhật trước.

Một mô hình **optimistic concurrency** khái niệm:

~~~text
READ cart WHERE id = X
  -> lấy state, version = 5

SAVE cart WHERE id = X AND version = 5
  -> cập nhật state, version = 6
  -> thành công khi đúng 1 hàng được cập nhật

Nếu 0 hàng được cập nhật:
  -> dữ liệu đã đổi hoặc bản ghi không còn;
  -> reload, xử lý conflict hoặc retry theo chính sách có kiểm soát
~~~

Mô hình này cần được triển khai bằng thao tác có điều kiện thực sự ở tầng lưu trữ, cùng transaction/đảm bảo atomicity theo database. Nó không tự đúng chỉ vì object trong memory có field **version**.

### 8.3. Retry, event và idempotency cũng tạo nhiều đường sửa

- **Retry** có thể lặp một thao tác sau khi yêu cầu đầu đã được xử lý nhưng phản hồi mất.
- **Event handler** có thể nhận lại cùng event; nếu chỉ **counter += 1** mỗi lần nhận, state có thể tăng hai lần.
- **Out-of-order events** có thể khiến dữ liệu cũ ghi đè dữ liệu mới.
- **Cache invalidation** có thể làm reader lấy snapshot cũ ngay sau khi storage đã đổi.

Nếu ràng buộc nghiệp vụ cần xử lý một lần hoặc theo phiên bản, phải thiết kế cơ chế idempotency, version/ordering, transaction hoặc reconciliation phù hợp. Không nên mặc định “dùng immutable data” giải quyết được lỗi phân tán.

## 9. Những kỹ thuật refactoring liên quan

| Dấu hiệu có bằng chứng | Kỹ thuật phù hợp để cân nhắc | Lợi ích mong đợi | Rủi ro cần kiểm tra |
| --- | --- | --- | --- |
| Nhiều nơi gán trực tiếp cùng field public. | **Encapsulate Variable / Encapsulate Field**. | Tập trung quyền ghi và invariant. | Getter/setter quá rộng vẫn cho phép trạng thái sai; API công khai có consumer cũ. |
| Caller nhận mảng mutable và sửa trực tiếp. | **Encapsulate Collection**. | Chỉ cho sửa qua thao tác có tên; reader nhận snapshot/readonly view. | Copy nông, alias nested, chi phí clone, yêu cầu live view. |
| Một biến tạm đổi vai trò và bị gán trong nhiều nhánh. | **Split Temporary Variable**, đặt tên giai đoạn. | Làm rõ luồng dữ liệu và định nghĩa–sử dụng. | Phá thứ tự phép tính hoặc đổi hành vi ở ca biên. |
| Hàm vừa truy vấn vừa làm thay đổi trạng thái ngầm. | **Separate Query from Modifier**. | Caller biết rõ thời điểm một thao tác có tác dụng phụ. | Ranh giới transaction, dữ liệu thay đổi giữa truy vấn và cập nhật. |
| Giá trị nhiều trường có bất biến chung. | **Introduce Value Object**, **Change Reference to Value** khi ngữ nghĩa phù hợp. | Truyền dữ liệu bất biến, bảo vệ bất biến. | Không phải mọi entity đều nên dùng value semantics; chi phí copy và identity quan trọng. |
| Nhiều component cùng điều phối trạng thái của một entity. | **Move Method/Extract Class** theo chủ sở hữu domain hoặc aggregate. | Tập trung chính sách và quyền ghi. | Đưa I/O và transaction vào sai tầng hoặc tạo God Class. |
| Nhiều nơi tự tính cùng giá trị suy ra. | **Replace Derived Variable with Query / Compute on Read**, nếu phù hợp. | Tránh cache giá trị suy ra bị lệch với nguồn. | Chi phí tính lại, yêu cầu snapshot, rounding hoặc consistency. |
| Shared object bị nhiều request cập nhật đồng thời. | Transaction, **optimistic locking**, atomic operation, queue theo key. | Giảm lost update và trạng thái không nhất quán. | Retry sai, deadlock, hiệu năng, thiếu bảo đảm storage. |

Đừng chọn kỹ thuật chỉ vì tên smell. Một thay đổi có thể cần **hai tầng giải pháp**: trong code, entity đóng gói state; trong database, cập nhật sử dụng phiên bản hoặc transaction.

### 9.1. **Separate Query from Modifier** không thay transaction

Một method vừa **getTotal()** vừa tự động “sửa” giảm giá hoặc ghi lại cache có thể làm caller bất ngờ. Tách **calculateTotal()** (query thuần) khỏi **applyDiscount()** (modifier) làm ý định rõ hơn.

Nhưng nếu luồng nghiệp vụ yêu cầu **kiểm tra tồn kho rồi giữ chỗ** như một thao tác nhất quán, không nên tách thành hai lời gọi độc lập từ caller mà không có transaction. Tên method cần làm rõ **ranh giới nguyên tử của use case**, không chỉ làm các method ngắn đi.

### 9.2. Không biến tất cả quyền ghi thành những setter vô điều kiện

~~~typescript
class Enrollment {
  status: "ACTIVE" | "COMPLETED" = "ACTIVE";
  completedCount = 0;
}
~~~

Thay bằng **setStatus** và **setCompletedCount** mà caller nào cũng có thể gọi không thật sự bảo vệ bất biến. API miền **completeLesson(lessonId)** có thể phù hợp hơn nếu nó kiểm tra bài hợp lệ, chống trùng và cập nhật trạng thái một cách nhất quán.

**Đóng gói tốt là đóng gói trách nhiệm và quy tắc, không chỉ đổi field public thành setter public.**

## 10. Dữ liệu suy ra, cache và snapshot: ba tình huống cần phân biệt

### 10.1. Dữ liệu suy ra bị ghi ở nhiều nơi

~~~typescript
type OrderTotals = {
  lines: CartLine[];
  subtotalVnd: number;
};

function addLine(order: OrderTotals, line: CartLine): void {
  order.lines.push(line);
  order.subtotalVnd += line.unitPriceVnd * line.quantity;
}
~~~

Nếu một nơi khác chỉ sửa **line.quantity** mà quên cập nhật **subtotalVnd**, dữ liệu bị lệch. Có thể:

- Tính subtotal từ **lines** mỗi lần cần, nếu chi phí hợp lý.
- Giữ cache nhưng chỉ để **một owner** cập nhật và invalidation đúng.
- Dùng dữ liệu đã **chốt theo giao dịch** nếu tổng tiền của đơn đã thanh toán không được phép thay đổi theo giá hiện tại.

Không có cách nào luôn đúng: tổng tiền đã chốt của hóa đơn **không nên** tùy tiện tính lại từ giá bán hiện hành, còn subtotal giỏ chưa chốt có thể tính lại an toàn từ các dòng đã chuẩn hóa.

### 10.2. Cache trả tham chiếu mutable cho caller

~~~typescript
const cache = new Map<string, CartLine[]>();

function readCachedLines(cartId: string): CartLine[] | undefined {
  return cache.get(cartId);
}
~~~

Caller có thể sửa **cache.get(cartId)?.[0].quantity** mà không đi qua nơi nạp hoặc cập nhật cache. Nếu cache chỉ dành cho đọc, có thể trả snapshot, immutable view hoặc một API query có ranh giới rõ.

Nếu cache được thiết kế để hỗ trợ cập nhật, phải nói rõ **quyền ghi, cách đồng bộ và chính sách invalidation**, không giả định mọi caller sẽ tự tuân thủ.

### 10.3. Snapshot đã chốt không phải live state

Một báo giá có hiệu lực tại thời điểm checkout có thể cần lưu:

- **amountVnd** đã được chấp nhận;
- danh sách sản phẩm, số lượng và đơn giá tại thời điểm chốt;
- mã hoặc phiên bản chính sách giảm giá/phí nếu cần giải trình;
- thời điểm và định danh giao dịch.

Đổi sản phẩm trong giỏ sau đó không được làm thay đổi báo giá/hóa đơn lịch sử, dù đang dùng chung một đối tượng hoặc thư viện tính giá. Do đó **copy dữ liệu khi chốt** có thể là một phần nghiệp vụ, không chỉ kỹ thuật tránh alias.

## 11. Liên hệ Mutable Data với các code smell khác

| Code smell | Quan hệ với nhiều vị trí sửa cùng dữ liệu | Điểm khác biệt |
| --- | --- | --- |
| **Long Method** | Biến tạm bị gán nhiều nhánh khiến khó xác định giá trị tại điểm đọc. | Một method dài có thể hoàn toàn thuần, không có dữ liệu chia sẻ. |
| **Large Class** | Một lớp gom nhiều nguồn thay đổi và expose nhiều state public. | Lớp lớn giữ một bộ bất biến qua API có kiểm soát có thể hợp lý. |
| **Feature Envy** | Module ngoài sửa sâu field của object khác thay vì gọi hành vi của chủ sở hữu. | Đọc dữ liệu để hiển thị không tự chứng minh Feature Envy. |
| **Shotgun Surgery** | Một quy tắc cập nhật phải sửa nhiều writer để không lệch nhau. | Nhiều nơi cùng tiêu thụ kết quả không phải luôn là Shotgun Surgery. |
| **Duplicate Code** | Kiểm tra trạng thái hoặc phép tính cập nhật được sao chép trong nhiều hàm. | Các hàm trông giống nhau có thể thuộc chính sách độc lập. |
| **Data Clumps** | Cụm field liên quan bị sửa rời rạc, làm mất invariant liên trường. | Chúng cũng có thể chỉ được đọc; Data Clumps không yêu cầu mutation. |
| **Primitive Obsession** | Mã/trạng thái/đơn vị được lưu bằng string/number tự do và bị ghi sai từ nhiều nơi. | Một kiểu nguyên thủy đơn lẻ có thể thiếu ngữ nghĩa dù không có nhiều writer. |

Ví dụ, nếu mọi controller tự sửa **enrollment.completedCount**, **enrollment.status** và **enrollment.completedLessons** theo ba quy tắc khác nhau, rủi ro chính là **mất chủ sở hữu của bất biến**, có thể đi kèm Feature Envy và Shotgun Surgery. Nếu vẫn đặt ba setter vô điều kiện ở cùng một class, code nhìn gọn hơn nhưng gốc vấn đề chưa được giải quyết.

## 12. Dùng bằng chứng và chỉ số để ưu tiên điều tra

| Bằng chứng/chỉ số | Có thể giúp gì? | Không tự chứng minh |
| --- | --- | --- |
| **Số vị trí gán/mutate trên field** | Tìm những giá trị có nhiều đường ghi. | Nhiều writer đều không hợp lý; có thể là các thao tác qua một owner kiểm soát. |
| **Alias/call graph/data flow** | Nhìn object đi qua module và nơi nào có khả năng sửa gián tiếp. | Phân tích tĩnh luôn bắt được mọi reflection, plugin và nguồn ghi runtime. |
| **Phạm vi sống của biến và object** | Tìm dữ liệu tồn tại lâu hơn cần thiết hoặc đi qua nhiều boundary. | Scope dài luôn sai; dữ liệu nghiệp vụ có vòng đời dài là bình thường. |
| **Lịch sử bug và incident** | Tìm lost update, trạng thái không nhất quán, sửa ngoài dự đoán. | Một sự cố đơn lẻ luôn phản ánh lỗi mutable data. |
| **Git churn/co-change** | Xem quy tắc update thường phải đổi ở nhiều nơi. | Nhiều file cùng đổi luôn là Shotgun Surgery. |
| **Test và coverage** | Kiểm tra invariant, lỗi biên, đường ghi và tương tác. | Coverage cao bảo đảm xử lý đồng thời và I/O đúng. |
| **Concurrency/version conflicts** | Tìm nguồn ghi đè dữ liệu, retry hoặc cạnh tranh theo key. | Mọi conflict cần giải quyết bằng lock; có khi optimistic concurrency phù hợp hơn. |
| **Thời gian debug và số bước để truy nguồn** | Đo chi phí hiểu luồng thay đổi trước/sau refactor. | Một phép đo đơn lẻ đã loại yếu tố kinh nghiệm nhóm hoặc tải hệ thống. |

Không đặt ngưỡng cứng kiểu **“hơn ba writer là smell”**. Một aggregate có mười thao tác hợp lệ qua cùng API có thể an toàn hơn một object được hai service sửa trực tiếp mà không kiểm tra version.

### 12.1. Bằng chứng mạnh để ưu tiên

Ưu tiên điều tra cao khi:

- Có bug được tái hiện: số tiền thay đổi sau khi chốt, trạng thái bị ghi đè, dữ liệu đọc lại không khớp.
- Một thay đổi yêu cầu phải cập nhật nhiều đường ghi và từng bị bỏ sót.
- Caller có thể sửa object mà không cần đi qua quyền/bất biến.
- Cache hoặc ORM trả ra tham chiếu mutable cho nhiều phần không cùng sở hữu.
- Một transaction đang thiếu atomicity, retry hoặc kiểm tra phiên bản.

Ngược lại, nếu một vùng mã có mutation cục bộ dễ đọc, test tốt và không có người dùng ngoài phạm vi, việc đổi nó sang cấu trúc bất biến phức tạp có thể không mang lợi ích.

## 13. Quy trình chẩn đoán một giá trị bị sửa ở nhiều nơi

### Bước 1 — Chọn một giá trị và sự cố/kịch bản cụ thể

Ví dụ: **cart.lines[0].quantity** từ 1 thành 10 mà người dùng chỉ thêm một sản phẩm. Ghi thời điểm đọc, đối tượng nào được log, yêu cầu đang chạy và hành vi mong đợi.

### Bước 2 — Xác định phạm vi identity và lưu trữ

Hỏi đây là object RAM, snapshot API, store UI, cache, ORM entity hay hàng DB. Một **CartState** được clone ở mỗi request không phải cùng object dù cùng **cartId**, trong khi hai request có thể vẫn ghi chung **hàng DB**.

### Bước 3 — Liệt kê **mọi đường ghi**

Tìm assignment, nested assignment, mutating method như **push/splice/sort/reverse**, setter, callback, action/reducer, ORM flush và API update. Kiểm tra helper nhận object mutable, các alias được trả qua getter và nơi khởi tạo reference.

Với code chạy động, kết hợp log/trace/debugger nếu có; **Find Usages** hoặc grep không đủ chứng minh không có writer ẩn qua plugin, DI và mã sinh.

### Bước 4 — Lập bảng điều kiện và thứ tự

Với mỗi writer, ghi:

- Đầu vào được phép và validation đã chạy?
- Bất biến nào phải đúng trước/sau?
- Có chờ I/O hoặc gọi callback ở giữa đọc–ghi?
- Có sửa cùng object hoặc cùng hàng database với writer khác?
- Khi thất bại hoặc retry, dữ liệu có thể bị sửa một phần không?

### Bước 5 — Nêu giả thuyết cùng phản chứng

| Giả thuyết | Bằng chứng cần tìm | Phản chứng hợp lý |
| --- | --- | --- |
| Caller sửa nhầm qua alias. | Mảng/object chung, thay đổi không qua API owner. | Dữ liệu được clone sâu ở ranh giới và không còn alias chung. |
| Nhiều writer dùng quy tắc khác nhau. | Các đường ghi bỏ qua cùng một invariant hoặc format. | Mọi writer đều đi qua API duy nhất đã bảo vệ invariant. |
| Cache subtotal bị lệch. | Dòng hàng đổi mà subtotal cache không được invalidated. | Subtotal được tính lại từ nguồn tại mỗi lần đọc hoặc cache update đồng bộ. |
| Lost update do async. | Hai thao tác đọc trước await rồi cùng ghi bản cũ. | Cập nhật có điều kiện/atomic hoặc theo queue với test concurrency. |
| Refactoring thêm copy mới làm view không cập nhật. | Snapshot bị xem như live view. | Contract có chủ đích là snapshot và UI dùng subscription khác. |

### Bước 6 — Viết test tại điểm bất biến, không chỉ tại từng method

Test chuỗi thao tác từ nhiều nguồn như **add → sync quantity → import → quote**, thứ tự lỗi, snapshot và đầu vào biên. Nếu có cập nhật đồng thời ở storage, dùng integration/concurrency test được thiết kế để buộc conflict xảy ra; không trông chờ race ngẫu nhiên trong unit test.

### Bước 7 — Chọn thay đổi nhỏ nhất giải quyết nguyên nhân

Có thể chỉ cần đổi một getter thành trả bản sao, giảm scope của biến, đặt tên method **update** thay vì **get**, hoặc di chuyển quy tắc vào entity. Nếu nguy cơ là concurrency, phải bổ sung chiến lược cập nhật atomic/versioning, không chỉ tạo class mới.

### Bước 8 — Đo lại bằng cùng kịch bản

Sau refactor, người đọc xác định được nơi sở hữu trạng thái chưa? Có bao nhiêu đường ghi được phép? Mọi đường ghi có dùng cùng invariant không? Snapshot và live state có đúng hợp đồng không? Test nhiều nguồn và lỗi đồng thời còn đạt không? Có tạo thêm copy hoặc vòng phụ thuộc không cần thiết không?

## 14. Các tình huống thực hành phân biệt nguyên nhân

### Tình huống A — Biến tạm trong một Long Method

~~~typescript
let feeVnd = 0;
if (isExpress) feeVnd = 50_000;
if (isRemote) feeVnd += 20_000;
~~~

**Chẩn đoán:** có nhiều lần ghi nhưng chúng nằm trong một scope cục bộ dễ xác định. Vấn đề có thể là thứ tự chính sách hoặc tên biến, **chưa chắc** là shared Mutable Data. Nếu method dài khiến thứ tự khó hiểu, có thể đặt tên **baseFeeVnd**, **remoteSurchargeVnd** rồi tổng hợp; giữ hành vi, test khi cả hai điều kiện đúng.

### Tình huống B — Mảng được trả thẳng từ repository/cache

Một repository in-memory có **getItems() { return this.items; }**. Controller gọi **getItems().push(...)** mà không qua **addItem**.

**Chẩn đoán:** collection nội bộ bị lộ; API query vô tình thành đường ghi. Cân nhắc trả snapshot hoặc readonly view thực sự, có method update mang tên và validation, test caller không thể sửa nguồn. Nếu cache cần live view, quy định contract rõ thay vì dùng cùng method cho hai mục đích.

### Tình huống C — Hai request lưu cùng bản ghi

Hai thiết bị cùng mở một giỏ, mỗi thiết bị chỉnh sản phẩm khác và gửi toàn bộ cart payload. Lần lưu sau ghi đè payload của lần trước.

**Chẩn đoán:** không chỉ là alias trong RAM mà là **lost update ở storage**. Cần thiết kế version/ETag, optimistic locking, patch operations có điều kiện hoặc merge theo nghiệp vụ và xử lý conflict với người dùng. Clone local object không tự giải quyết.

### Tình huống D — Thay vì mutate, copy nông

Một developer đổi **const next = state** thành **const next = {...state}**, nhưng state có **items: CartLine[]** và code vẫn viết **next.items[0].quantity++**.

**Chẩn đoán:** nested object vẫn được chia sẻ. Cần clone đường dữ liệu bị đổi, tạo immutable update đúng cấu trúc hoặc dùng API state management hỗ trợ, test cả state cũ và mới.

### Tình huống E — Không nên clone toàn bộ mỗi lần

Một tác vụ phân tích cần cộng một triệu số trong mảng cục bộ không bị chia sẻ. Có đề xuất tạo mảng mới ở mỗi vòng lặp chỉ để tránh **sum += number**.

**Chẩn đoán:** biến tích lũy cục bộ có một writer và không có alias; mutation ở đây rõ và thường hiệu quả. Tạo cấu trúc bất biến lớn có thể tăng chi phí mà không giải quyết rủi ro có thật.

### Tình huống F — Entity có invariant nhưng nhiều public setters

Một **Enrollment** expose **setCompletedCount**, **setRequiredCount**, **setStatus**, mỗi controller tự quyết định lúc gọi.

**Chẩn đoán:** nhiều vị trí có thể sửa cùng **trạng thái miền** và tạo tổ hợp không hợp lệ. API **completeLesson** hoặc một operation giữ invariant có thể phù hợp hơn setter rời. Tìm cách xử lý retry và đồng thời nếu nhiều request cập nhật cùng enrollment.

### Tình huống G — Snapshot hóa đơn dùng chung object với giỏ

Checkout lưu tham chiếu **invoice.lines = cart.lines**. Sau khi đổi quantity trong giỏ, hóa đơn đã chốt xuất lại với tổng mới.

**Chẩn đoán:** alias vượt ranh giới **dữ liệu lịch sử** và **dữ liệu đang chỉnh**. Khi chốt hóa đơn, lưu snapshot bất biến theo hợp đồng, bao gồm đơn giá, quantity và chính sách đã áp dụng nếu cần. Không chỉ sửa phương thức tính tổng hóa đơn.

### Tình huống H — Event handler ghi cùng counter

Một hệ thống nhận webhook thanh toán hai lần cho cùng transaction; handler đều **paidOrdersCount += 1**.

**Chẩn đoán:** lỗi có thể đến từ **at-least-once delivery** và thiếu idempotency, không chỉ mutable counter. Cần định danh sự kiện/giao dịch, xác minh các lần xử lý đã ghi và dùng transaction/unique constraint hoặc cơ chế phù hợp. Không giả định xử lý event đúng một lần chỉ vì code có một handler.

### Tình huống I — UI store có nhiều action

State store có nhiều action **addItem**, **removeItem**, **setQuantity**, nhưng mỗi action đi qua reducer thuần, tạo state mới và được test đầy đủ.

**Chẩn đoán:** có nhiều **đường yêu cầu thay đổi**, nhưng không nhất thiết nhiều nơi sửa shared object trực tiếp. Nếu reducer có quyền sở hữu và invariant rõ, thiết kế có thể hợp lý. Đếm tên action không phải tiêu chí đủ của Mutable Data smell.

## 15. Bài tập tự kiểm tra

### Bài 1 — **const** có ngăn mutation không?

~~~typescript
const profile = { preferences: { theme: "light" } };
const alias = profile.preferences;
alias.theme = "dark";
~~~

**Hỏi:** **profile.preferences.theme** là gì? Tại sao?

**Gợi ý:** Giá trị là **"dark"**. **const** không ngăn sửa object; **alias** và **profile.preferences** trỏ tới cùng object nested.

### Bài 2 — Spread có tạo snapshot an toàn?

~~~typescript
const original = { items: [{ sku: "A", quantity: 1 }] };
const copy = { ...original };
copy.items[0].quantity = 5;
~~~

**Hỏi:** **original.items[0].quantity** là bao nhiêu? Sửa thế nào để giữ original?

**Gợi ý:** Là **5** vì copy nông chia sẻ mảng và item. Với cấu trúc hiện có, cần tạo mảng mới và copy item trên đường sửa, hoặc dùng một API immutable update phù hợp; không lạm dụng JSON stringify cho mọi kiểu.

### Bài 3 — Nhiều writer hay một owner?

Một entity **ShoppingCart** có năm method public mang ý nghĩa nghiệp vụ; field lines private, các method đều dùng cùng **ensureOpen** và test invariant.

**Hỏi:** Có nên tạo năm service riêng chỉ vì có năm method sửa state?

**Gợi ý:** Không có cơ sở. Có nhiều thao tác hợp lệ nhưng **một owner** và một bộ invariant. Việc chia ra nhiều service có thể khiến quyền sở hữu bị phân tán; cần lịch sử thay đổi và bằng chứng trước khi Extract Class.

### Bài 4 — Readonly có đủ để bảo vệ nested array?

~~~typescript
type Snapshot = Readonly<{ lines: CartLine[] }>;
~~~

**Hỏi:** Caller có thể gọi **snapshot.lines.push(...)** trong TypeScript không? Cần làm gì?

**Gợi ý:** Có, vì **Readonly** chỉ ngăn gán lại field **lines**, chưa làm mảng nested thành readonly. Có thể dùng **readonly Readonly<CartLine>[]** cho type và trả bản sao ở ranh giới nếu cần bảo vệ runtime; cấu trúc sâu hơn cần chiến lược sâu hơn.

### Bài 5 — Lost update ở async

Hai lần gọi **incrementWithPause()** ở mục 8 cùng đọc **state.count = 0**, sau đó đều ghi **1**.

**Hỏi:** Vì sao kết quả không phải 2, dù ứng dụng chỉ có một event loop?

**Gợi ý:** Hai lời gọi đọc cùng giá trị trước điểm **await**, rồi lần lượt ghi kết quả tính từ giá trị cũ. Sự xen kẽ làm mất một lần tăng. Cần thiết kế thao tác cập nhật có phạm vi nguyên tử phù hợp hoặc điều phối quyền ghi.

### Bài 6 — Sửa giỏ qua getter

**getCartLines()** trả trực tiếp array mutable nội bộ. Một component chỉ muốn vẽ preview nhưng vô tình chạy **sort()** trên mảng.

**Hỏi:** Điều gì có thể xảy ra?

**Gợi ý:** **sort()** sửa mảng tại chỗ, làm thay đổi thứ tự trong owner và các alias khác. Có thể sắp xếp bản sao ở UI, trả snapshot hoặc readonly interface với ranh giới rõ. Nếu thứ tự gốc có ý nghĩa, thêm regression test.

### Bài 7 — Cache subtotal hay tính lại?

Giỏ có **lines** và **subtotalVnd**; hai đường ghi được phép sửa lines, nhưng chỉ một nơi cập nhật subtotal.

**Hỏi:** Có hai phương án chính nào và nên chọn theo gì?

**Gợi ý:** Tính subtotal từ lines khi đọc hoặc giữ cache chỉ cập nhật qua một owner/invalidation được kiểm soát. Đánh giá chi phí tính lại, hiệu năng, tính nhất quán, snapshot đã chốt và test khi thay quantity/import.

### Bài 8 — Mutable entity không đồng nghĩa concurrent safe

Hàm **Cart.setQuantity** bảo vệ invariant đúng trong RAM; hai request tải cùng cart version rồi lưu đè vào database.

**Hỏi:** Tại sao encapsulation chưa đủ?

**Gợi ý:** Mỗi instance có thể hợp lệ nhưng các request cập nhật **cùng bản ghi** dựa trên phiên bản cũ. Cần version check, transaction/atomic update hoặc cơ chế merge phù hợp với domain.

### Bài 9 — Hai nơi có thể sửa cùng số tiền

**Invoice.totalVnd** bị cập nhật bởi job tính lại giá và controller chỉnh dòng, trong khi hóa đơn đã ISSUED.

**Hỏi:** Vấn đề chính có thể là gì?

**Gợi ý:** Mất invariant của dữ liệu đã chốt và quyền sở hữu trạng thái. Cần xác định luật sửa sau phát hành, snapshot/chứng từ điều chỉnh và đường cập nhật hợp lệ; không đơn thuần đổi field thành **private** rồi cung cấp setter vô điều kiện.

### Bài 10 — Đổi mutation sang return object mới

Một PR đổi **updateCart(cart)** (sửa tại chỗ) thành **updateCart(cart): Cart** (trả bản mới), nhưng caller cũ bỏ qua giá trị trả về và vẫn đọc **cart**.

**Hỏi:** Đây có phải refactor bảo toàn hành vi?

**Gợi ý:** Không khi contract của caller từng dựa vào mutation. Phải rà soát mọi caller và kiểm thử sự thay đổi về identity, snapshot/live view. Có thể migrate theo từng nhóm và đặt tên/kiểu giúp ngăn bỏ qua kết quả khi thiết kế cho phép.

## 16. Mẫu ghi chú chẩn đoán khi review Mutable Data

| Mục | Nội dung cần ghi |
| --- | --- |
| **Giá trị đang điều tra** | Field, object, collection, cache key hoặc bản ghi DB cụ thể nào? |
| **Triệu chứng** | Giá trị thay đổi ngoài dự đoán, bị lệch, quá cũ, lost update hay bị sửa sau khi chốt? |
| **Identity và vòng đời** | Tham chiếu nào cùng object? Dữ liệu tồn tại trong request, process, DB, cache hay nhiều service? |
| **Nguồn khởi tạo** | Input nào tạo giá trị, validation đã xảy ra chưa, có dữ liệu lịch sử không? |
| **Các đường ghi** | Assignment, nested mutation, setter, helper, callback, ORM, event và request nào có quyền sửa? |
| **Các đường đọc** | Tính tiền, UI, serializer, thông báo hoặc job nào bị tác động? |
| **Bất biến** | Trạng thái/quan hệ giữa các field, đơn vị, thứ tự, giới hạn và quyền sửa nào phải giữ? |
| **Thứ tự và đồng thời** | Có **await**, retry, transaction, version, lock hoặc event out-of-order không? |
| **Phản chứng** | Mutation cục bộ đã có owner và test tốt? Snapshot/live view được thiết kế có chủ đích? |
| **Giải pháp nhỏ nhất** | Đặt tên/giảm scope, Encapsulate Collection, owner API, snapshot, immutable value hay atomic update? |
| **Test bảo vệ** | Chuỗi thao tác, input biên, alias, snapshot, trạng thái đã chốt và cập nhật đồng thời. |
| **Tiêu chí thành công** | Số đường ghi không kiểm soát giảm; bất biến rõ; nguồn sai lệch truy được; test và contract đúng. |

## Ghi nhớ

- **Dữ liệu mutable không tự sai.** Smell xuất hiện khi cùng một giá trị có nhiều đường sửa thiếu kiểm soát, làm nguồn thay đổi và tính hợp lệ khó suy luận.
- **Theo dõi cả tham chiếu, không chỉ tên biến.** Object và mảng có thể bị sửa thông qua alias; spread, **const** hoặc **Readonly** nông không tự giải quyết chia sẻ nested state.
- **Xác định chủ sở hữu quyền ghi.** API mang ý nghĩa miền và encapsulation thường tốt hơn public setter hoặc helper rời rạc cùng sửa state.
- **Tách dữ liệu suy ra, live view và snapshot.** Giá trị tổng tiền giỏ có thể tính lại; hóa đơn đã chốt thường cần lưu kết quả lịch sử theo contract.
- **Refactor bảo toàn hành vi phải có test**, kể cả thứ tự sửa, caller đang giữ alias và dữ liệu sai hợp đồng. Thêm validation hoặc đổi từ mutate sang return-new có thể là thay đổi hành vi riêng.
- **Một owner trong code không tự giải quyết concurrency.** Khi nhiều request/process ghi cùng storage, phải xem transaction, optimistic locking, idempotency và retry ở ranh giới phù hợp.
- **Chọn kỹ thuật theo bằng chứng**, không cấm mọi **let**, **push** hoặc áp immutable object cho toàn hệ thống chỉ để đạt chỉ số thẩm mỹ.

Khi nghi ngờ Mutable Data, hãy lần lượt trả lời: **“Đây có thật sự là cùng một giá trị hay chỉ cùng tên?”, “Những đường nào có thể ghi nó trực tiếp hoặc qua alias?”, “Ai chịu trách nhiệm giữ bất biến khi nhiều thao tác cùng xảy ra?”**. Ba câu hỏi đó biến một triệu chứng khó truy vết thành một giả thuyết thiết kế có thể kiểm chứng và refactor có kiểm soát.
