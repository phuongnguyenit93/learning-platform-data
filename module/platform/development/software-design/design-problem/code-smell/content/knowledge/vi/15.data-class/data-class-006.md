# Đánh giá mô hình dữ liệu bất biến và cách tổ chức theo hướng hàm

Một lớp **OrderData** chứa các trường công khai, getter/setter và hầu như không có hành vi. Nhiều service khác truy cập các trường ấy để kiểm tra số lượng, tính tiền và thay đổi trạng thái. Khi xem lại, nhóm phát triển cho rằng đó là **Data Class** và muốn chuyển mọi phép tính vào các phương thức của lớp.

Nhưng một nhóm khác cố ý dùng **bản ghi dữ liệu bất biến** cùng **hàm thuần**: dữ liệu thể hiện trạng thái, các hàm trong một module miền thể hiện quy tắc, và lớp điều phối chỉ phụ trách I/O. Ở thiết kế này, bản ghi không có phương thức **không đồng nghĩa thiếu trách nhiệm**. Các quy tắc vẫn có chủ sở hữu, dễ kiểm thử và không làm thay đổi dữ liệu đầu vào.

Hai tình huống có thể giống nhau khi chỉ nhìn số phương thức. Vì thế, khi gặp **Data Class (lớp chỉ chứa dữ liệu)**, câu hỏi không phải “lớp có đủ hành vi chưa?”, mà là **“Bất biến, quyết định và quyền sở hữu dữ liệu có được thể hiện rõ và bảo vệ ở đúng ranh giới không?”**

Bài học thuộc chương **Lớp chỉ chứa dữ liệu** của module Code Smell. Ta sẽ nhận diện rủi ro khi hành vi bị đẩy ra ngoài dữ liệu, phân biệt với thiết kế bất biến theo hướng hàm, dùng ngữ cảnh, kiểm thử và chỉ số để đánh giá, rồi chọn cách refactoring phù hợp thay vì áp dụng **Move Method** hoặc **Extract Class** một cách máy móc.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Data Class đáng nghi** với **DTO**, bản ghi bất biến, snapshot, sự kiện và mô hình miền theo hướng hàm.
2. Nhận diện dấu hiệu rò rỉ bất biến: trường có thể sửa tùy ý, nhiều caller lặp quy tắc, hoặc một phép tính nghiệp vụ được triển khai ở nhiều nơi.
3. Thiết kế hàm thuần nhận dữ liệu và trả kết quả hay trạng thái mới, không thay đổi đối số đầu vào.
4. Hiểu giới hạn của **Readonly**, **Object.freeze**, structural typing và immutable data trong TypeScript/JavaScript.
5. Chọn giữa **mô hình bất biến + hàm miền**, **value object có phương thức** hoặc **aggregate quản lý vòng đời**, dựa trên yêu cầu thực tế.
6. Kiểm chứng refactoring bằng test về bất biến, giá trị biên, ánh xạ dữ liệu, tác dụng phụ và hợp đồng bên ngoài.

## 1. Data Class là tín hiệu chẩn đoán, không phải lệnh cấm dữ liệu thuần

**Data Class** thường mô tả một lớp có nhiều trường hoặc getter/setter, nhưng hành vi có ý nghĩa lại nằm ở các lớp khác. Dấu hiệu nguy hiểm xuất hiện khi mọi nơi có thể **tự sửa trường** và **tự định nghĩa cách diễn giải** những trường đó. Một thay đổi quy tắc có thể buộc nhiều service sửa cùng lúc, làm phát sinh Duplicate Code hoặc Shotgun Surgery.

Tuy nhiên, **data-only structure** có thể là lựa chọn hoàn toàn có chủ đích:

| Cấu trúc | Mục đích thường gặp | Có cần phương thức nghiệp vụ không? |
| --- | --- | --- |
| **DTO (Data Transfer Object)** | Truyền dữ liệu qua API, message hoặc giữa các tầng. | Thường không; nó phục vụ hợp đồng chuyển dữ liệu. |
| **Read model / projection** | Chứa dữ liệu tối ưu cho truy vấn, báo cáo hoặc hiển thị. | Không nhất thiết; nó thường không quyết định nghiệp vụ. |
| **Event / snapshot** | Ghi nhận điều đã xảy ra hoặc trạng thái tại một thời điểm. | Thường được xem là dữ liệu bất biến, không phải đối tượng điều khiển luồng. |
| **Immutable record của functional domain** | Biểu diễn trạng thái rõ ràng để hàm thuần xử lý. | Có thể không có phương thức; quy tắc nằm trong các hàm/module có tên. |
| **Mutable entity chỉ có setter** | Đại diện trạng thái miền nhưng cho phép caller thay đổi tùy ý. | Đáng nghi nếu bất biến và chuyển trạng thái bị phân tán. |
| **Value object** | Bảo vệ đơn vị, bất biến và phép toán có nghĩa. | Có thể có phương thức, hoặc được biểu diễn bằng factory + hàm thuần. |

Một cấu trúc có thể chứa **không phương thức** mà vẫn giữ đúng vai trò trong kiến trúc. Ngược lại, việc thêm hàng chục getter, setter, **toString** hoặc helper vào class không tự chữa Data Class nếu **quyết định nghiệp vụ vẫn không có chủ sở hữu**.

### 1.1. Hai câu hỏi trước khi gắn nhãn smell

**Câu hỏi A: Đối tượng này có được thiết kế để chứa dữ liệu hay để bảo vệ hành vi?**

Nếu nó là DTO mô tả JSON của một đối tác, việc không có hành vi miền có thể là đúng. Nếu nó là **Order** và mọi caller trực tiếp sửa **status**, **total** hoặc **paidAt**, cần xem liệu bất biến nghiệp vụ có bị bỏ ngỏ.

**Câu hỏi B: Nếu quy tắc thay đổi, sửa ở đâu?**

Nếu một hàm thuần **cartSubtotalVnd** sở hữu cách tính tổng và mọi luồng dùng hàm ấy, quyền sở hữu có thể rõ dù **Cart** không có method. Nếu API, job và màn hình đều tự nhân **unitPrice × quantity**, hành vi đang rải rác và có nguy cơ lệch nhau.

**Đừng đánh giá chỉ bằng cú pháp dấu chấm**. **cart.subtotal()** và **subtotalVnd(cart)** có thể thể hiện cùng một trách nhiệm nếu hợp đồng, tính bất biến và cách dùng đều được kiểm soát.

## 2. Phân biệt hành vi bị thất lạc với mô hình theo hướng hàm

Trong thiết kế hướng đối tượng phong phú (*rich domain model*), trạng thái và hành vi liên quan thường nằm trong cùng đối tượng. Trong mô hình chức năng (*functional domain*), dữ liệu có thể tách khỏi hàm nhưng vẫn **nằm trong một module/chính sách nhất quán**, với luồng dữ liệu tường minh và không có thao tác sửa ngầm.

Hai phương án đều có thể tốt. Sự khác nhau không nằm ở mục tiêu “có bao nhiêu class”, mà ở cách chúng thực thi các nguyên tắc:

- **Bất biến được bảo vệ:** không thể tạo hoặc duy trì trạng thái sai qua API hợp lệ.
- **Quy tắc có chủ sở hữu:** thay một chính sách không cần sửa nhiều bản sao không kiểm soát.
- **Đường dữ liệu rõ:** ai cung cấp đầu vào, ai nhận kết quả, khi nào phát sinh side effect.
- **Kiểm thử được:** có thể thử logic quan trọng mà không cần khởi động toàn bộ hạ tầng.
- **Ngữ nghĩa ổn định:** tên, đơn vị, trạng thái và kết quả thể hiện đúng nghiệp vụ.

### 2.1. So sánh ba cách tổ chức

| Tiêu chí | Data Class mutable bị lạm dụng | Immutable data + pure functions | Rich domain object/aggregate |
| --- | --- | --- | --- |
| Trạng thái | Caller thường có thể sửa trực tiếp. | Không sửa bản gốc; trả giá trị mới. | Được bao bọc, thay đổi qua hành vi hợp lệ. |
| Quy tắc nghiệp vụ | Rải trong nhiều service, helper, caller. | Ở các hàm/module miền có tên rõ. | Trong phương thức hoặc chính sách tương tác cùng aggregate. |
| Lý do thay đổi | Khó tìm, có thể phải sửa nhiều nơi. | Rõ nếu các hàm được tổ chức theo khái niệm. | Rõ nếu object có trách nhiệm kết dính. |
| Kiểm thử | Dễ phải dựng nhiều state hoặc mock. | Hàm thuần thường dễ thử theo bảng dữ liệu. | Có thể thử chuyển trạng thái và bất biến trên object. |
| Rủi ro riêng | Setter phá bất biến, hành vi nhân bản. | Bypass factory, mutable reference lồng sâu, rò I/O vào hàm. | Aggregate quá lớn, phụ thuộc hạ tầng, state mutation khó theo dõi. |
| Phù hợp | Không phải mục tiêu thiết kế. | Tính toán/biến đổi dữ liệu và trạng thái có thể biểu diễn theo giá trị. | Identity, vòng đời và ràng buộc chuyển trạng thái cần quản lý chặt. |

Một DTO vẫn có thể có kiểu **mutable** do framework hoặc serializer, nhưng đó không tự chứng minh domain cho phép thay đổi tùy ý. Ranh giới DTO–domain phải được phân biệt và kiểm tra.

## 3. Ví dụ xuyên suốt: giỏ hàng và các quy tắc bị đặt rải rác

Giả sử ứng dụng bán hàng có quy tắc trong phạm vi bài:

- Một dòng giỏ hàng gồm **sku**, **unitPriceVnd**, **quantity**.
- **sku** phải là chuỗi không trắng, duy nhất trong giỏ.
- **unitPriceVnd** là số nguyên an toàn, không âm; **quantity** là số nguyên an toàn, lớn hơn 0.
- Tổng giỏ tính bằng tổng **unitPriceVnd × quantity** và phải còn biểu diễn được bằng số nguyên an toàn.
- Giỏ trống có tổng bằng **0 VND**.
- Khi thêm dòng hoặc đổi số lượng, cần giữ **trạng thái trước đó** để có thể so sánh hoặc tiếp tục sử dụng.

Các quy tắc này là **giả định minh họa**. Trong sản phẩm thực, đơn giá có thể cần Money value object, mã SKU có chính sách chuẩn hóa riêng, giỏ hàng có thể cho phép cùng SKU ở nhiều dòng vì biến thể sản phẩm, và việc xác nhận giá phải thực hiện lại khi thanh toán. Hãy đối chiếu với đặc tả trước khi refactor.

### 3.1. Phiên bản mutable với trường dữ liệu bị mở

~~~typescript
type MutableCartLine = {
  sku: string;
  unitPriceVnd: number;
  quantity: number;
};

class CartData {
  lines: MutableCartLine[] = [];
}

function addCartLineMutable(
  cart: CartData,
  line: MutableCartLine
): void {
  cart.lines.push(line);
}

function calculateTotalInCheckout(cart: CartData): number {
  return cart.lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
}

function calculateTotalInReport(cart: CartData): number {
  // Một nơi khác tự tính cùng quy tắc.
  let total = 0;

  for (const line of cart.lines) {
    total += line.unitPriceVnd * line.quantity;
  }

  return total;
}
~~~

Các đoạn mã trên có thể cho cùng số với dữ liệu đơn giản, nhưng **không có ranh giới nào bảo vệ dữ liệu**. Một caller có thể thêm dòng số lượng âm hoặc sửa trực tiếp giá:

~~~typescript
const cart = new CartData();

addCartLineMutable(cart, {
  sku: "BOOK-1",
  unitPriceVnd: 90_000,
  quantity: 2
});

cart.lines[0].quantity = -100; // Không bị CartData ngăn.
cart.lines.push({
  sku: "BOOK-1",
  unitPriceVnd: Number.NaN,
  quantity: 1
});
~~~

Vấn đề không chỉ là **CartData ít phương thức**. Vấn đề là:

1. **Bất biến** nằm ngoài đối tượng hoặc hoàn toàn không được kiểm tra.
2. **Caller** có thể tạo trạng thái không hợp lệ.
3. **Quy tắc tổng tiền** có các bản sao và có thể bị sửa lệch.
4. **Hành vi cập nhật** không nói rõ đối tượng ban đầu có bị sửa hay không.

Trường hợp này là ứng viên cần cải thiện. Nhưng vẫn có nhiều cách hợp lý; không có quy tắc bắt buộc phải biến mọi hàm thành method của **CartData**.

## 4. Thiết kế lại thành immutable data và các hàm miền

Ta chọn một thiết kế theo hướng hàm: **Cart** là bản ghi dữ liệu chỉ đọc, còn **createCart**, **addCartLine**, **changeCartLineQuantity** và **cartSubtotalVnd** là các hàm có tên, cùng được sở hữu bởi một module giỏ hàng.

Mục tiêu của ví dụ là **không thay đổi dữ liệu đầu vào** và bảo đảm các thao tác được cung cấp đều tạo ra giỏ hợp lệ. Để minh họa an toàn runtime, factory sao chép và đóng băng các đối tượng trong cấu trúc vốn chỉ gồm các trường nguyên thủy.

### 4.1. Dữ liệu và factory có kiểm tra bất biến

~~~typescript
type CartLine = Readonly<{
  sku: string;
  unitPriceVnd: number;
  quantity: number;
}>;

type Cart = Readonly<{
  lines: ReadonlyArray<CartLine>;
}>;

function createCart(lines: ReadonlyArray<CartLine> = []): Cart {
  const seenSkus = new Set<string>();
  let totalVnd = 0;

  for (const line of lines) {
    if (typeof line.sku !== "string" ||
        line.sku.trim() === "") {
      throw new Error("INVALID_SKU");
    }

    if (seenSkus.has(line.sku)) {
      throw new Error("DUPLICATE_SKU");
    }
    seenSkus.add(line.sku);

    if (!Number.isSafeInteger(line.unitPriceVnd) ||
        line.unitPriceVnd < 0) {
      throw new RangeError("INVALID_UNIT_PRICE_VND");
    }

    if (!Number.isSafeInteger(line.quantity) ||
        line.quantity <= 0) {
      throw new RangeError("INVALID_CART_QUANTITY");
    }

    const lineTotal = line.unitPriceVnd * line.quantity;
    if (!Number.isSafeInteger(lineTotal)) {
      throw new RangeError("CART_TOTAL_OVERFLOW");
    }

    totalVnd += lineTotal;
    if (!Number.isSafeInteger(totalVnd)) {
      throw new RangeError("CART_TOTAL_OVERFLOW");
    }
  }

  const frozenLines = Object.freeze(
    lines.map(line => Object.freeze({ ...line }))
  );

  return Object.freeze({ lines: frozenLines });
}
~~~

Factory kiểm tra **từng dòng, tính duy nhất của SKU và tổng an toàn** trước khi trả về dữ liệu. Trong ví dụ này, cấu trúc có độ sâu cố định: Cart chứa mảng các CartLine, mỗi dòng chỉ chứa **string/number**. Việc sao chép và đóng băng cả mảng lẫn từng dòng tạo ra một đồ thị giá trị được đóng băng trong phạm vi cấu trúc đã khai báo.

**Đừng suy ra rằng Object.freeze tự đóng băng sâu mọi object.** Nó chỉ đóng băng trực tiếp đối tượng được gọi. Ở đây ta chủ động gọi **Object.freeze** cho từng dòng trước khi đóng băng mảng và Cart. Nếu CartLine chứa object, Date hoặc Map, cách này chưa đủ để đảm bảo bất biến runtime của nội dung bên trong.

Đoạn minh họa cũng giả định đầu vào được gọi theo kiểu TypeScript **CartLine**. Nếu nhận dữ liệu **unknown** từ HTTP/JSON, phải xác thực rằng giá trị là object phù hợp và các trường có đúng loại trước khi gọi factory; truy cập **line.sku** trên null sẽ gây lỗi kỹ thuật, không phải lỗi nghiệp vụ mong muốn.

### 4.2. Thao tác thêm dòng trả về Cart mới

~~~typescript
function addCartLine(
  cart: Cart,
  newLine: CartLine
): Cart {
  return createCart([...cart.lines, newLine]);
}
~~~

Hàm **không gọi push**, không sửa **cart.lines**, và không lưu thay đổi vào một biến toàn cục. Nó xây một mảng đầu vào mới rồi để factory xác thực lại toàn bộ trạng thái.

Lợi ích của cách đơn giản này là bất biến tập trung tại factory. Đổi lại, mỗi lần cập nhật có chi phí **duyệt và sao chép** theo kích thước giỏ; đây là một trade-off có thể chấp nhận cho nhiều giỏ hàng nhỏ, nhưng không nên mặc định tối ưu với một tập dữ liệu cực lớn.

### 4.3. Đổi số lượng trả lại một trạng thái mới

~~~typescript
function changeCartLineQuantity(
  cart: Cart,
  sku: string,
  newQuantity: number
): Cart {
  const exists = cart.lines.some(
    line => line.sku === sku
  );

  if (!exists) {
    throw new Error("CART_LINE_NOT_FOUND");
  }

  const nextLines = cart.lines.map(line =>
    line.sku === sku
      ? { ...line, quantity: newQuantity }
      : line
  );

  return createCart(nextLines);
}
~~~

Cấu trúc trả về mới chỉ thay số lượng của dòng có SKU tương ứng. Factory vẫn là nơi kiểm tra **số lượng nguyên dương**, tổng an toàn và các bất biến khác; không cần lặp lại logic ấy trong mỗi hàm cập nhật.

**Thứ tự lỗi** trong ví dụ là: nếu SKU không tồn tại, trả **CART_LINE_NOT_FOUND** trước khi xét số lượng. Nếu nghiệp vụ yêu cầu xác thực số lượng trước, đó là một hợp đồng khác cần thống nhất. Không nên vô tình đổi thứ tự trong lúc refactor.

### 4.4. Phép tính tổng là hàm thuần

~~~typescript
function cartSubtotalVnd(cart: Cart): number {
  return cart.lines.reduce(
    (total, line) =>
      total + line.unitPriceVnd * line.quantity,
    0
  );
}
~~~

Trong phạm vi **Cart được tạo qua createCart** và không bị bỏ qua kiểm tra, factory đã xác nhận các tích và tổng đều là số nguyên an toàn. Vì vậy phép tính này có thể dùng trực tiếp dữ liệu được bảo đảm.

**Hạn chế quan trọng:** type **Cart** hiện là kiểu cấu trúc của TypeScript. Một caller khác vẫn có thể tự tạo object tương thích về hình dạng nhưng không đi qua **createCart**. Muốn bảo đảm chỉ có Cart đã hợp lệ mới được dùng xuyên toàn bộ codebase, có thể dùng branded type chỉ xuất qua module, class với constructor private, hoặc API kiểm tra input tại ranh giới. Thiết kế mẫu **không tự chống mọi cách ép kiểu hoặc JavaScript không kiểm tra kiểu**.

### 4.5. Thử trạng thái trước và sau

~~~typescript
const empty = createCart();

const withBook = addCartLine(empty, {
  sku: "BOOK-1",
  unitPriceVnd: 90_000,
  quantity: 2
});

const withPen = addCartLine(withBook, {
  sku: "PEN-1",
  unitPriceVnd: 12_500,
  quantity: 1
});

const updated = changeCartLineQuantity(
  withPen,
  "BOOK-1",
  3
);

console.log(cartSubtotalVnd(empty));    // 0
console.log(cartSubtotalVnd(withBook)); // 180000
console.log(cartSubtotalVnd(withPen));  // 192500
console.log(cartSubtotalVnd(updated));  // 282500
~~~

Mỗi biến đại diện một **snapshot**. Việc tạo **updated** không làm đổi **withPen**, **withBook** hoặc **empty**. Đây là tính chất hữu ích cho test, undo/redo, ghi nhật ký thay đổi hay xử lý luồng dữ liệu, nhưng không phải lý do để dùng immutable model trong mọi hệ thống.

## 5. “Không có method” không có nghĩa “thiếu hành vi miền”

Điểm dễ nhầm của Data Class là nhìn thấy **Cart** chỉ có một trường **lines** rồi kết luận “cần Move Method sang Cart”. Trong thiết kế trên:

- **createCart** sở hữu điều kiện tạo trạng thái hợp lệ.
- **addCartLine** sở hữu ý định thêm một dòng.
- **changeCartLineQuantity** sở hữu ý định thay số lượng.
- **cartSubtotalVnd** sở hữu công thức tổng tiền.
- Các hàm được đặt cùng **một module miền có tên rõ**, với API công khai giới hạn.

Như vậy, hành vi không bị **thất lạc**; nó chỉ được biểu diễn dưới dạng **hàm nhận trạng thái** thay vì **method trên trạng thái**. Muốn đánh giá thiết kế, hãy xem các hàm có kết dính, có chung hợp đồng và có được sử dụng nhất quán hay không.

### 5.1. Phân biệt hai mẫu tương tự bề ngoài

**Mẫu A: “Anemic model” gây rủi ro**

~~~typescript
function checkout(cart: CartData): number {
  // Tự tính tổng tại checkout.
  return cart.lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
}

function generateInvoice(cart: CartData): number {
  // Lại tự tính tổng tại nơi tạo hóa đơn.
  return cart.lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );
}
~~~

Hai bên đều tự diễn giải dữ liệu; cùng quy tắc có thể bị sửa lệch. Nếu còn có setter cho phép giá âm, tác hại càng rõ. Vấn đề là **thiếu nguồn sở hữu quy tắc và bất biến**, không phải vì thiếu ký hiệu method.

**Mẫu B: “Functional core” có chủ sở hữu**

~~~typescript
function checkoutSubtotal(cart: Cart): number {
  return cartSubtotalVnd(cart);
}

function invoiceSubtotal(cart: Cart): number {
  return cartSubtotalVnd(cart);
}
~~~

Hai caller dùng cùng phép tính đã được định nghĩa tại module miền. Trong code thật, có thể không cần hai wrapper **checkoutSubtotal** và **invoiceSubtotal** nếu chúng chỉ delegate mà không bảo vệ hợp đồng riêng; ví dụ này chỉ minh họa ranh giới sử dụng.

**Quy tắc đánh giá:** nếu một quyết định được triển khai đúng một nơi có tên và được kiểm thử, không nhất thiết phải chuyển nó thành method mới.

### 5.2. Khi nào một class giàu hành vi hợp lý hơn?

Nếu đối tượng có **identity**, cần quản lý một **vòng đời trạng thái** hoặc phải giữ bất biến liên quan nhiều thao tác, phương thức được đóng gói trong entity/aggregate có thể giúp hạn chế những đường chuyển trạng thái bất hợp lệ.

Ví dụ một **OrderAggregate** có thể chỉ cho phép **confirm()** khi đơn ở trạng thái DRAFT và đã có dòng hàng; **cancel()** có quy tắc khác sau khi đã xác nhận. Việc cho caller tạo bản ghi **{status: "CONFIRMED"}** tùy ý có thể phá invariant nếu không có một API chuyển tiếp kiểm soát.

Ngay cả khi chọn immutable state machine trả về Order mới, ta vẫn phải sở hữu quy tắc chuyển trạng thái và bảo vệ cập nhật đồng thời ở tầng lưu trữ. **Hàm thuần không tự thay thế giao dịch, locking hay idempotency**.

## 6. Giới hạn kỹ thuật của “bất biến” trong TypeScript/JavaScript

**Bất biến** có nhiều cấp độ. Không phân biệt chúng sẽ dẫn đến nhận định sai rằng “chỉ cần Readonly là xong”.

### 6.1. Readonly là rào cản khi kiểm tra kiểu, không phải runtime

~~~typescript
type Shipment = Readonly<{
  carrierId: string;
  deliveredAtMs: number | null;
}>;

const shipment: Shipment = {
  carrierId: "carrier-1",
  deliveredAtMs: null
};

// TypeScript ngăn việc gán thông thường:
// shipment.carrierId = "carrier-2";
~~~

Khi được kiểm tra kiểu đầy đủ, **Readonly** giúp hạn chế phép gán qua thuộc tính. Nhưng JavaScript runtime không tự đóng băng object; mã dùng **any**, ép kiểu không an toàn hoặc JavaScript thuần có thể vẫn thay đổi được dữ liệu.

**ReadonlyArray** cũng là bảo vệ trong kiểu dữ liệu, không tự ngăn một tham chiếu mutable khác dùng **push**.

### 6.2. Object.freeze chỉ đóng băng nông

~~~typescript
const raw = {
  line: { quantity: 2 }
};

Object.freeze(raw);

// Điều này vẫn có thể thay đổi object nằm bên trong:
raw.line.quantity = 3;
~~~

**Object.freeze(raw)** chỉ đóng băng các thuộc tính trực tiếp của **raw**. **raw.line** là một object khác và chưa bị đóng băng. Việc freeze sâu phải xem cấu trúc dữ liệu thực tế, kể cả chu kỳ tham chiếu và các object đặc biệt.

Trong ví dụ Cart, từng CartLine được sao chép và freeze, mảng cũng được freeze, cuối cùng Cart được freeze; các trường lá đều là giá trị nguyên thủy. Như vậy ta bảo vệ được đồ thị cụ thể đó mà không tuyên bố có một thuật toán deep-freeze chung cho mọi dữ liệu.

### 6.3. Date, Map và đối tượng có trạng thái nội tại

Một **Date** có các phương thức thay đổi thời gian, như **setTime**. Chỉ gọi Object.freeze trên Date không nhất thiết ngăn những phương thức đó thay đổi trạng thái nội tại. **Map** và **Set** cũng có thao tác thay đổi phần lưu trữ nội tại mà cơ chế freeze thông thường không biến chúng thành persistent collection.

Vì vậy, nếu muốn một record bất biến chứa thời điểm, có thể lưu **số mili giây** được xác thực hoặc chuỗi thời gian chuẩn hóa theo hợp đồng thay vì giữ tham chiếu Date mutable. Nếu dùng Date/Map/Set, cần cách sao chép, bao bọc hoặc cấu trúc dữ liệu phù hợp.

### 6.4. Structural typing có thể vượt qua factory

~~~typescript
const notValidated: Cart = {
  lines: [{
    sku: "",
    unitPriceVnd: -10,
    quantity: 0
  }]
};
~~~

Về mặt hình dạng, object này phù hợp với **Cart** đã khai báo nhưng vi phạm bất biến nghiệp vụ. Điều đó cho thấy **Readonly** và **factory** chỉ tạo rào cản mạnh khi các caller thực sự dùng API mong muốn.

Có thể tăng rào cản bằng cách **không xuất kiểu dữ liệu thô cho việc tự dựng**, dùng class với constructor private, branded type chỉ có factory tạo, hoặc bắt buộc parser ở ranh giới. Nhưng đừng khẳng định những biện pháp kiểm tra kiểu có thể thay cho runtime validation ở HTTP/JSON.

### 6.5. Tính bất biến có chi phí

Tạo trạng thái mới có thể cần:

- Sao chép mảng, map hoặc object, tăng số lần cấp phát.
- Kiểm tra lại bất biến, có thể lặp công việc trên tập dữ liệu lớn.
- Quản lý nhiều snapshot nếu giữ lịch sử dài.
- Áp dụng **structural sharing** hoặc persistent data structures để giảm chi phí khi cần.

Với giỏ hàng nhỏ, cách sao chép toàn bộ thường dễ hiểu và đủ tốt. Với một cấu trúc hàng triệu phần tử cập nhật liên tục, cần đo hiệu năng thực tế, chọn cấu trúc dữ liệu phù hợp và kiểm tra rủi ro chia sẻ tham chiếu mutable. **Immutable không mặc nhiên nhanh hơn, nhưng cũng không mặc nhiên chậm tới mức phải tránh.**

## 7. Functional core và imperative shell: đặt I/O ở đâu?

Một mô hình bất biến dễ phát huy lợi ích khi chia rõ:

- **Functional core:** các hàm tính toán và biến đổi trạng thái dựa trên đầu vào rõ ràng, không gọi HTTP, database, đồng hồ hệ thống hoặc gửi thông báo.
- **Imperative shell:** phần điều phối đọc dữ liệu, lấy thời gian hiện tại, gọi các hàm miền, lưu kết quả và thực hiện tác dụng phụ.

Ví dụ đơn giản:

~~~typescript
type CartRepository = {
  saveSnapshot: (cart: Cart) => Promise<void>;
};

async function addLineAndSave(
  previous: Cart,
  line: CartLine,
  repository: CartRepository
): Promise<Cart> {
  const next = addCartLine(previous, line);
  await repository.saveSnapshot(next);
  return next;
}
~~~

**addCartLine** là biến đổi thuần từ trạng thái cũ sang trạng thái mới. **addLineAndSave** là phần điều phối có tác dụng phụ, cần xử lý lỗi lưu trữ và hợp đồng repository. Nếu thao tác lưu thất bại, hàm sẽ reject; ví dụ chưa mô tả retry hoặc xử lý giao dịch.

Trong hệ thống thật, nếu nhiều request cùng thêm dòng vào một giỏ ở database, hai request có thể cùng đọc một snapshot và ghi đè nhau. **Immutable Cart không tự ngăn lost update**. Cần versioning, conditional update, transaction, optimistic concurrency hoặc cơ chế tương đương ở nơi lưu trữ theo yêu cầu nghiệp vụ.

### 7.1. Sơ đồ phân chia trách nhiệm

~~~mermaid
flowchart TD
  API["HTTP / Job / UI"] --> PARSE["Parse & validate input"]
  PARSE --> APP["Application service"]
  APP --> CORE["Functional core: Cart + hàm miền"]
  CORE --> APP
  APP --> DB["Repository / transaction"]
  APP --> EVENT["Event / notification"]
~~~

Ranh giới này không có nghĩa mọi hệ thống phải theo functional programming thuần. Nó là một cách **giảm sự phụ thuộc của quy tắc miền vào hạ tầng** để kiểm thử và thay đổi chính sách rõ hơn.

### 7.2. Không đặt những quyết định phụ thuộc ngữ cảnh vào cấu trúc dữ liệu thuần

Giỏ hàng có thể biết **tổng giá theo đơn giá đã ghi nhận**, nhưng kiểm tra **tồn kho hiện tại**, **khuyến mãi còn hiệu lực** hoặc **quyền mua một mặt hàng** phụ thuộc dữ liệu bên ngoài đang thay đổi.

Không nên thêm **isInStock()** vào Cart nếu phương thức ấy tự truy vấn database và giỏ đang được định nghĩa là giá trị bất biến thuần. Có thể dùng một **InventoryPolicy** hoặc application service kiểm tra dữ liệu mới nhất tại thời điểm thao tác, đồng thời bảo vệ tính nhất quán khi giữ hàng.

**Bất biến nội tại** và **quy tắc dựa vào hệ thống bên ngoài** cần được tách theo quyền sở hữu, dù cả hai cùng đọc thông tin của giỏ.

## 8. Khi nào Data Class thật sự đáng refactor?

Những tín hiệu dưới đây thường mạnh hơn số lượng getter/setter:

| Tín hiệu | Vì sao đáng nghi | Cần kiểm chứng |
| --- | --- | --- |
| Nhiều caller gán trực tiếp trường miền quan trọng. | Có thể bỏ qua bất biến hoặc chuyển trạng thái hợp lệ. | Có test cho đường cập nhật bất hợp lệ không? |
| Các service tự tính cùng quyết định từ một nhóm trường. | Quy tắc bị nhân bản và có thể lệch theo thời gian. | Các biểu thức có thực sự cùng chính sách không? |
| Trường hiển thị ra ngoài nhưng caller tự diễn giải ý nghĩa. | Ranh giới khái niệm không rõ; có thể có Feature Envy. | Caller có phải là adapter/presenter hợp lệ không? |
| Đổi một bất biến phải sửa nhiều nơi. | Dấu hiệu Shotgun Surgery hoặc thiếu nơi sở hữu. | Các nơi có cùng một lý do thay đổi không? |
| Dữ liệu được serialize rồi dựng lại mà không xác thực. | Đối tượng ở trạng thái sai có thể đi vào domain. | Điểm parse và kiểm tra runtime nằm ở đâu? |
| Test nghiệp vụ buộc mock nhiều service để tính một con số thuần. | Logic có thể đang bị trộn với I/O. | Có thể trích xuất một hàm thuần có hợp đồng rõ không? |
| Đơn vị hoặc vai trò chỉ suy đoán từ tên biến ngắn. | Dễ nhầm số tiền/tiền tệ, thời điểm/độ dài. | Value object hoặc tên có đơn vị có mang lại lợi ích thật không? |

Trước khi refactor, hãy xác định **trách nhiệm thực tế**. Một DTO từ bên ngoài có thể cố ý không xác thực chính sách miền; trách nhiệm ấy nằm tại parser hoặc domain boundary. Việc cố nhồi **calculateShippingFee** vào DTO HTTP sẽ trộn tầng giao tiếp với tầng nghiệp vụ.

## 9. Chọn kỹ thuật theo nguyên nhân, không theo tên smell

| Tình huống được xác nhận | Lựa chọn có thể phù hợp | Nguy cơ khi áp dụng máy móc |
| --- | --- | --- |
| Mutable fields cho phép caller phá bất biến. | **Encapsulate Field**, factory và thao tác cập nhật hợp lệ; hoặc mô hình bất biến. | Chỉ tạo getter/setter vẫn cho phép mọi giá trị sai. |
| Nhiều nơi tự tính cùng công thức từ data object. | **Extract Function** vào module miền, hoặc **Move Method** vào value object. | Gộp nhầm hai chính sách có ngữ cảnh khác nhau. |
| Nhóm trường luôn đi cùng nhau và có bất biến. | **Introduce Parameter Object / Extract Class / Value Object**. | Tạo túi dữ liệu lớn nhưng quy tắc vẫn rải rác. |
| Chuyển trạng thái theo vòng đời phức tạp. | Entity/aggregate có hành vi hoặc state machine thuần. | Cho phép caller dựng trạng thái bất kỳ, bỏ qua concurrency. |
| Mô hình dữ liệu đã là DTO/snapshot. | **Giữ nguyên data-only**, bảo vệ hợp đồng ở adapter. | Nhét logic domain vào DTO và ràng buộc kiến trúc sai tầng. |
| Module theo hướng hàm có state bất biến và pure functions. | **Giữ cách tổ chức theo hàm** nếu chủ sở hữu quy tắc rõ. | Chuyển method vào class chỉ vì mục tiêu “rich domain”. |
| Class quá lớn, gánh nhiều lý do thay đổi. | Tách trách nhiệm bằng module/policy/aggregate hợp lý. | Gộp mọi data vào một object có nhiều method không liên quan. |

**Move Method** không phải đáp án mặc định cho mọi Data Class. Trong một thiết kế hướng hàm, chuyển phép tính thành method có thể tăng coupling hoặc làm khó tái sử dụng dưới dạng hàm thuần, trong khi không cải thiện bất biến. Ngược lại, nếu entity đang có identity và luật chuyển trạng thái bị dồn vào service, đưa hành vi vào entity có thể giúp caller không thể bypass luật một cách dễ dàng.

## 10. Kiểm thử một mô hình bất biến và các hàm thuần

### 10.1. Test kết quả và không sửa snapshot trước

Các ví dụ sau theo phong cách Jest/Vitest, giả sử các kiểu và hàm ở phần trước đã được khai báo hoặc import trong cùng module test.

~~~typescript
describe("immutable Cart", () => {
  it("preserves previous snapshots when adding and updating", () => {
    const empty = createCart();

    const withBook = addCartLine(empty, {
      sku: "BOOK-1",
      unitPriceVnd: 90_000,
      quantity: 2
    });

    const withPen = addCartLine(withBook, {
      sku: "PEN-1",
      unitPriceVnd: 12_500,
      quantity: 1
    });

    const updated = changeCartLineQuantity(
      withPen,
      "BOOK-1",
      3
    );

    expect(cartSubtotalVnd(empty)).toBe(0);
    expect(cartSubtotalVnd(withBook)).toBe(180_000);
    expect(cartSubtotalVnd(withPen)).toBe(192_500);
    expect(cartSubtotalVnd(updated)).toBe(282_500);

    expect(withPen.lines.find(
      line => line.sku === "BOOK-1"
    )?.quantity).toBe(2);
  });

  it("rejects duplicate SKU and invalid quantity", () => {
    const first = createCart([{
      sku: "BOOK-1",
      unitPriceVnd: 90_000,
      quantity: 2
    }]);

    expect(() => addCartLine(first, {
      sku: "BOOK-1",
      unitPriceVnd: 90_000,
      quantity: 1
    })).toThrow("DUPLICATE_SKU");

    expect(() =>
      changeCartLineQuantity(first, "BOOK-1", 0)
    ).toThrow("INVALID_CART_QUANTITY");
  });

  it("freezes the value graph used in this example", () => {
    const cart = createCart([{
      sku: "BOOK-1",
      unitPriceVnd: 90_000,
      quantity: 1
    }]);

    expect(Object.isFrozen(cart)).toBe(true);
    expect(Object.isFrozen(cart.lines)).toBe(true);
    expect(Object.isFrozen(cart.lines[0])).toBe(true);
  });
});
~~~

Bài test bảo vệ **kết quả** và **snapshot cũ**, không chỉ kiểm tra số lượng method. Việc kiểm tra **Object.isFrozen** phản ánh lựa chọn kỹ thuật cụ thể của ví dụ; nếu thay bằng persistent collection hay thiết kế bảo toàn dữ liệu theo cách khác, test hợp đồng về **không thay đổi state đầu vào** quan trọng hơn test buộc gọi freeze.

### 10.2. Test biên và số học an toàn

| Đầu vào | Mong đợi | Điều bảo vệ |
| --- | --- | --- |
| Giỏ trống | Tổng 0 VND | Đường cơ bản. |
| SKU trắng | Từ chối INVALID_SKU | Không tạo dòng không xác định. |
| Hai dòng cùng SKU | Từ chối DUPLICATE_SKU | Tính duy nhất trong giả định. |
| Unit price -1 | Từ chối INVALID_UNIT_PRICE_VND | Giá không âm. |
| Quantity 0 hoặc 1,5 | Từ chối INVALID_CART_QUANTITY | Số nguyên dương. |
| NaN, Infinity, số vượt safe integer | Từ chối ở trường tương ứng | Không nhận số bất thường. |
| Tích giá × số lượng vượt safe integer | Từ chối CART_TOTAL_OVERFLOW | Tránh sai số lớn. |
| SKU không tồn tại khi đổi quantity | Từ chối CART_LINE_NOT_FOUND | Hợp đồng cập nhật. |
| Đổi quantity hợp lệ | Cart cũ không đổi, Cart mới có tổng mới | Tính bất biến quan sát được. |

Với hệ thống dùng tiền thật, có thể chọn **bigint** hoặc Money type phù hợp, xác nhận cách làm tròn, thuế và đơn vị. Những vấn đề đó phải được xác định bằng đặc tả, không giải quyết bằng cách tự đổi kiểu trong một refactoring chỉ nhằm khắc phục Data Class.

### 10.3. Test hàm thuần bằng phản ví dụ

Một hàm được xem là thuần trong mô hình minh họa nếu với cùng một **Cart** hợp lệ, nó cho cùng kết quả, không sửa dữ liệu và không gọi I/O hoặc đồng hồ hệ thống. Có thể kiểm tra:

- **Tính nhất quán:** cartSubtotalVnd(cart) trả cùng số khi gọi nhiều lần.
- **Tính bất biến:** thêm một dòng không thay Cart trước.
- **Tính độc lập thứ tự:** nếu SKU duy nhất và tổng không phụ thuộc thứ tự, đảo thứ tự dòng không đổi subtotal.
- **Tính hợp lệ:** mọi Cart tạo thành công qua API factory có các dòng hợp lệ và subtotal là số nguyên an toàn.
- **Tính bảo toàn:** đổi số lượng một SKU không làm thay SKU và giá của các dòng khác.

Với property-based test, phải sinh **Cart hợp lệ** trong miền dữ liệu an toàn. Sinh số bất kỳ mà không kiểm soát overflow có thể làm test thất bại vì chính guard hợp lệ đang hoạt động, không phải vì phép tính sai.

### 10.4. Contract và integration test vẫn cần thiết

Unit test của createCart không xác nhận rằng API, CSV importer hoặc database serializer **thực sự gọi createCart** khi đưa dữ liệu vào domain. Cần test ranh giới để bắt những con đường bỏ qua parser/factory.

Nếu domain trả Cart mới nhưng repository chỉ ghi một phần dòng hoặc ghi đè thay đổi của request khác, test hàm thuần vẫn xanh. Phải dùng integration test và bảo đảm nhất quán ở tầng lưu trữ theo rủi ro thực tế.

## 11. Chẩn đoán trước khi refactor: quan sát điều gì?

Một nhận định Data Class tốt có **bằng chứng về bảo trì hoặc hành vi**, không chỉ câu “class này trống method”.

| Dấu hiệu/chỉ số | Cách dùng | Giới hạn |
| --- | --- | --- |
| **Số nơi ghi trường** | Tìm caller có thể phá bất biến. | DTO mutable phục vụ serializer có thể là ngoại lệ hợp lý. |
| **Số bản sao quy tắc** | Phát hiện cùng phép tính hoặc validation rải ở nhiều module. | Hai quy tắc giống cú pháp có thể khác ngữ nghĩa. |
| **Số điểm sửa cho một chính sách** | Xem khả năng Shotgun Surgery. | Thay đổi hợp đồng xuyên tầng hợp lệ vẫn có thể sửa nhiều file. |
| **Độ phức tạp khi test công thức** | Nhiều mock cho một phép tính thuần gợi ý logic trộn với I/O. | Một số nghiệp vụ thật cần thông tin từ hệ thống ngoài. |
| **Số đường tạo dữ liệu không qua validation** | Đánh giá khả năng sinh trạng thái sai. | Static type không quan sát toàn bộ input runtime. |
| **Tần suất lỗi do mutation/aliasing** | Cung cấp bằng chứng thực tế cho immutable snapshots. | Không có lỗi ghi nhận không có nghĩa không có rủi ro. |
| **Chi phí sao chép/GC** | Quyết định có cần structural sharing hoặc thiết kế khác. | Không suy luận hiệu năng từ số dòng hoặc kiểu tổ chức. |
| **Thời gian hiểu và sửa một chính sách** | Đánh giá quyền sở hữu có rõ hơn không. | Cần ca thực tế và phản hồi review, không dựa vào một cảm nhận. |

Nếu dự án đã có mô hình theo hướng hàm, **không có method trong record** là trạng thái dự kiến. Phải xem các hàm có được tổ chức và kiểm thử đúng không trước khi gọi là smell.

## 12. Quy trình ra quyết định và refactoring từng bước

### Bước 1 — Xác định vai trò của cấu trúc

Nó là DTO, snapshot, read model, event, functional record, value object hay entity có identity và vòng đời? Đừng chuyển logic vào một DTO chỉ vì thấy nhiều field.

### Bước 2 — Ghi các bất biến và điểm có thể phá chúng

Với giỏ hàng: SKU duy nhất, quantity nguyên dương, giá VND không âm, subtotal an toàn. Tìm những nơi đang **push**, **splice**, gán trực tiếp hoặc tạo dữ liệu qua **as Cart** mà bỏ qua validation. Xác nhận các quy tắc này có thật theo nghiệp vụ.

### Bước 3 — Tìm quyền sở hữu quy tắc hiện tại

Nếu có ba hàm tính tổng trong ba service, chúng có thật sự cùng một công thức và cùng mục đích? Nếu có, cần một nguồn triển khai. Nếu một hàm tính **giá đã giảm**, hàm khác tính **tổng trước thuế**, đừng gộp chỉ vì cùng có phép nhân số lượng.

### Bước 4 — Viết test theo đặc tả và characterization test

Bảo vệ đầu ra, trường hợp biên, lỗi và các thao tác thay đổi trạng thái. Khi mã cũ đã có hành vi sai, phân loại **sửa bug** riêng thay vì gọi tất cả thay đổi là refactoring giữ hành vi. Test quan trọng không chỉ là công thức, mà là **không phá state cũ** nếu chuyển sang mô hình bất biến.

### Bước 5 — Chọn chủ sở hữu nhỏ nhất hợp lý

Có thể đặt factory và các hàm thuần trong **Cart domain module**, hoặc xây value object/aggregate nếu bất biến và vòng đời cần sự bao bọc đối tượng. Mục tiêu là làm rõ hành vi và ranh giới, không phải “mọi hàm phải thành method”.

### Bước 6 — Đưa dữ liệu vào qua ranh giới được kiểm chứng

Tạo parser/mapper cho HTTP/CSV/DB, chuyển dữ liệu raw thành trạng thái hợp lệ. Nếu đổi từ mutable entity sang immutable snapshot, phải xác định cách repository serialize/deserialize và xử lý update. Không để caller bỏ qua đường tạo hợp lệ.

### Bước 7 — Di chuyển caller và bỏ logic cũ từng phần

Thay phép tính tổng tự viết bằng cartSubtotalVnd; thay thao tác push/gán bằng addCartLine/changeCartLineQuantity. Khi nhiều caller sử dụng kiểu cũ, có thể tạo adapter chuyển tiếp, bảo vệ hợp đồng và loại bỏ dần đường mutation.

### Bước 8 — Đọc lại toàn bộ luồng và đo kết quả

Các quy tắc quan trọng có còn một nơi sở hữu? Bất biến có được giữ ở mọi đường vào? Test có dễ hiểu hơn không? Những thay đổi trước đây đụng nhiều nơi đã được thu hẹp chưa? Chi phí tạo snapshot mới có chấp nhận được không?

**Dừng khi bằng chứng cho thấy thiết kế đã rõ và an toàn**, không cần tiếp tục chuyển mọi dữ liệu thành class có method.

## 13. Những cạm bẫy thường gặp

### 13.1. Cứ thấy data-only object là Move Method

**Triệu chứng:** DTO HTTP bắt đầu chứa xử lý thanh toán hoặc logic database vì “DTO phải có hành vi”.

**Hướng xử lý:** xác định nhiệm vụ của từng tầng. DTO có thể chỉ là hợp đồng dữ liệu; policy và domain module chịu trách nhiệm nghiệp vụ.

### 13.2. Gọi dữ liệu Readonly nhưng vẫn có alias mutable

**Triệu chứng:** một nơi giữ tham chiếu mảng ban đầu và thay nội dung sau khi Cart được dựng, khiến snapshot “bất biến” đổi theo.

**Hướng xử lý:** sao chép dữ liệu vào, hạn chế chia sẻ tham chiếu mutable, dùng freeze hoặc cấu trúc persistent khi cần; test rằng thay input cũ không ảnh hưởng snapshot.

### 13.3. Dùng Object.freeze như deep-freeze mặc định

**Triệu chứng:** object ngoài được freeze nhưng Date, Map hoặc các object lồng bên trong vẫn thay đổi được.

**Hướng xử lý:** hiểu đúng cấu trúc dữ liệu, loại bỏ mutable aliases hoặc sử dụng mô hình chỉ chứa các giá trị bất biến được kiểm chứng.

### 13.4. Đưa tất cả hàm vào một “DomainUtils”

**Triệu chứng:** các hàm cart, pricing, inventory, shipping, customer cùng nằm trong một module khổng lồ.

**Hướng xử lý:** tổ chức theo **khái niệm và lý do thay đổi**, không theo điểm chung hình thức rằng tất cả đều là hàm thuần. Functional design vẫn cần ranh giới trách nhiệm.

### 13.5. Trả trạng thái mới nhưng bỏ qua cập nhật đồng thời

**Triệu chứng:** hai request cùng đọc Cart cũ, mỗi request tạo Cart mới rồi ghi; kết quả sau cùng làm mất cập nhật của một request.

**Hướng xử lý:** optimistic locking, versioning hoặc transaction ở repository. Không quy trách nhiệm cho immutable data giải quyết concurrency bên ngoài tiến trình.

### 13.6. Tách hàm nhưng để lộ chi tiết kỹ thuật hạ tầng

**Triệu chứng:** hàm **cartSubtotalVnd** tự gọi HTTP service, đọc cơ sở dữ liệu hoặc lấy thời gian hiện tại.

**Hướng xử lý:** xác định input cần thiết từ bên ngoài rồi truyền vào hàm thuần, hoặc đặt phần I/O ở application service. Không bắt buộc mọi thứ thuần, nhưng ranh giới phải rõ.

### 13.7. Tạo một object mới nhưng không bảo vệ ngữ nghĩa

**Triệu chứng:** đưa unitPrice, quantity vào CartLine nhưng để các luồng tạo giá âm hoặc số lượng không nguyên, còn phép tính vẫn lặp trong nhiều nơi.

**Hướng xử lý:** factory/validator theo hợp đồng, hàm nghiệp vụ có chủ sở hữu rõ và test xuyên ranh giới. Chỉ gộp field không tự xóa được smell.

## 14. Liên hệ với các code smell khác

| Code smell | Mối liên hệ có thể gặp |
| --- | --- |
| **Feature Envy** | Helper ngoài liên tục đọc dữ liệu và tự quyết định bất biến của một domain object; nhưng một hàm thuần cùng module hoặc presenter đọc DTO có thể hoàn toàn hợp lý. |
| **Duplicate Code** | Nhiều caller tự nhân giá và số lượng, kiểm tra cùng điều kiện theo các cách riêng. |
| **Shotgun Surgery** | Đổi quy tắc giỏ hàng buộc sửa API, job và hóa đơn vì mỗi nơi tự diễn giải dữ liệu. |
| **Primitive Obsession** | CartLine chứa number và string không được ràng buộc đơn vị hoặc bất biến. |
| **Data Clumps** | Các trường sku/price/quantity đi cùng nhau và có thể cần một khái niệm dòng hàng rõ ràng. |
| **Large Class** | Cố chuyển tất cả hành vi vào một CartService hoặc Cart entity có thể tạo lớp nhiều trách nhiệm. |
| **Long Method** | Hàm điều phối checkout trộn validation, tính tổng, tồn kho, payment và notifications; có thể trích xuất functional core. |

Các quan hệ này gợi ý **giả thuyết**, không tự chứng minh cần refactor. Trước khi chọn kỹ thuật, xác nhận nơi nào thực sự sở hữu chính sách và thay đổi nào đang gây rủi ro.

## 15. Bài tập tự đánh giá

### Bài A — Bản ghi bất biến có phải Data Class đáng loại bỏ?

Một ứng dụng sử dụng **Readonly<OrderSummary>** chứa dữ liệu báo cáo. Các hàm định dạng nằm ở presenter và không có phép sửa trạng thái hay quy tắc nghiệp vụ trên bản ghi.

**Hướng phân tích:** Chưa có bằng chứng đây là smell. OrderSummary có thể là **read model/DTO** đúng trách nhiệm. Đừng chuyển quy tắc trình bày vào domain chỉ để object có thêm method.

### Bài B — Getter/setter cho phép phá bất biến

Một lớp OrderItem có **setQuantity(number)** cho phép quantity bằng -2. Các service phải tự kiểm tra trước khi gọi.

**Hướng phân tích:** Có nguy cơ rõ vì **setQuantity** không bảo vệ bất biến. Có thể encapsulate field và xác thực ở phương thức cập nhật, hoặc dùng immutable record + factory + hàm cập nhật. Chọn theo mô hình đang sử dụng và bảo vệ mọi đường tạo/cập nhật.

### Bài C — Có nên chuyển cartSubtotalVnd thành method?

Codebase đang dùng immutable Cart và một module với các hàm createCart, addCartLine, cartSubtotalVnd. Mọi caller đều dùng cùng hàm, test đầy đủ và không có quy tắc trùng.

**Hướng phân tích:** Không có lý do bắt buộc. Thiết kế theo hàm vẫn có chủ sở hữu. Chuyển thành method chỉ vì muốn Cart “rich” có thể không đem lại lợi ích về đúng nghĩa hoặc bảo trì.

### Bài D — Readonly có ngăn được Date đổi giá trị không?

Một event khai báo **Readonly<{ occurredAt: Date }>**. Một caller gọi **event.occurredAt.setTime(...)**.

**Hướng phân tích:** Readonly chỉ ngăn việc gán thuộc tính ở mức type, không làm Date bất biến. Có thể lưu timestamp chuẩn hóa dạng number/string, sao chép Date hoặc dùng abstraction phù hợp và kiểm tra ranh giới.

### Bài E — Tính bất biến có ngăn ghi đè hai request không?

Hai request cùng đọc snapshot giỏ hàng version 5, mỗi request thêm một dòng rồi lưu snapshot mới. Repository cho phép ghi đè vô điều kiện.

**Hướng phân tích:** Không. Mỗi snapshot có thể bất biến nhưng các cập nhật tranh chấp vẫn gây lost update. Cần conditional write/versioning/transaction và test tích hợp.

### Bài F — Khi nào nên dùng aggregate có hành vi?

Một đơn hàng có các trạng thái **DRAFT**, **CONFIRMED**, **CANCELLED**, chỉ cho phép xác nhận khi đã có dòng hàng; sau xác nhận không được thay đổi giá.

**Hướng phân tích:** Có bất biến theo vòng đời, cần một API chuyển trạng thái hợp lệ. Có thể là aggregate OOP với phương thức hoặc state machine thuần với dữ liệu bất biến; quan trọng là không cho caller tùy ý gán trạng thái và cần bảo vệ tính nhất quán khi lưu.

### Bài G — Giữ dữ liệu thô ở adapter nhưng dùng domain factory

Một importer CSV nhận quantity dưới dạng chuỗi. Nhóm muốn để **CartLine** trực tiếp chứa string để tránh chuyển đổi.

**Hướng phân tích:** Điều đó khiến format CSV lọt vào domain. Adapter nên parse định dạng, xử lý lỗi định dạng rõ ràng, rồi gọi createCart hoặc factory miền để xác thực bất biến của số lượng. Hai tầng có trách nhiệm khác nhau.

## 16. Checklist cho code review

Trước khi nhận xét một Data Class, hãy trả lời:

- **Vai trò:** đây là DTO, event, snapshot, functional record, value object hay entity có vòng đời?
- **Bất biến:** có trường nào caller có thể sửa trực tiếp làm dữ liệu sai không?
- **Chủ sở hữu:** các công thức và quyết định có một nơi rõ ràng hay bị phân tán?
- **Tính bất biến:** chỉ có Readonly trong type, hay đã xử lý alias và dữ liệu lồng nhau ở runtime khi cần?
- **Đầu vào:** có parser/factory xác thực dữ liệu bên ngoài không?
- **Thiết kế:** hàm thuần cùng module có đủ diễn đạt trách nhiệm hay cần class/aggregate bảo vệ identity và chuyển trạng thái?
- **I/O:** logic miền có thể test độc lập khỏi HTTP, database và đồng hồ hệ thống không?
- **Đồng thời:** cơ chế lưu trữ có ngăn lost update khi cần không?
- **Kiểm thử:** có test kết quả, biên, không mutate và contract ở các đường tích hợp không?
- **Chi phí:** cách mới làm tăng bao nhiêu sao chép, gián tiếp, phụ thuộc và diện thay đổi?

Một nhận xét pull request hữu ích có thể viết:

> **Vấn đề quan sát:** CartData cho phép caller thay đổi lines; ba service tự tính subtotal, có đường nhận quantity âm.  
> **Bất biến cần bảo vệ:** SKU duy nhất, quantity nguyên dương, đơn giá VND không âm, tổng an toàn.  
> **Phương án:** dùng Cart bất biến được tạo qua factory; đưa add/change/subtotal vào cùng module miền.  
> **Không đổi:** các use case vẫn xác định giá, tồn kho và I/O theo trách nhiệm riêng; không chuyển logic persistence vào Cart.  
> **Kiểm chứng:** test giá trị biên, snapshot trước–sau, caller mapping và contract lưu trữ.  
> **Tiêu chí:** không còn đường mutation tùy ý; mỗi quy tắc có một nơi sở hữu và có test bảo vệ.

Nhận xét này xác định **rủi ro cụ thể** và **lưới an toàn** rõ hơn câu “Data Class là code smell, chuyển hết function thành method”.

## Kết luận

Một cấu trúc chỉ chứa dữ liệu **không tự động là Data Class cần sửa**. DTO, event, snapshot và các bản ghi bất biến trong thiết kế hướng hàm thường có lý do tồn tại rõ ràng mà không cần phương thức. Vấn đề cần can thiệp là khi **bất biến bị bỏ ngỏ, caller tự sửa dữ liệu và cùng một quyết định nghiệp vụ bị nhân bản khắp hệ thống**.

Cách tổ chức theo hàm có thể giải quyết vấn đề bằng **dữ liệu hợp lệ được tạo qua factory**, **hàm thuần sở hữu quy tắc**, **trạng thái mới thay vì mutation ngầm** và **tầng điều phối quản lý I/O**. Nhưng phải hiểu giới hạn của Readonly, Object.freeze, structural typing và concurrency; không có một từ khóa nào tự bảo đảm an toàn end-to-end. Khi đối tượng thực sự có identity hoặc vòng đời phức tạp, một aggregate có hành vi hay state machine được kiểm soát có thể thích hợp hơn.

**Hãy đánh giá ranh giới trách nhiệm, bất biến, tính nhất quán và bằng chứng bảo trì trước khi quyết định Move Method, tạo class mới hoặc giữ immutable data cùng hàm thuần. Mục tiêu là mô hình dễ hiểu và khó dùng sai, không phải tăng số phương thức trên một lớp.**
