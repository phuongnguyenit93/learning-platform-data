# Phân tích nhánh lồng nhau, biến tạm và luồng dữ liệu khó theo dõi

> **Chương:** Hàm quá dài  
> **Trọng tâm:** Khi gặp **Long Method**, lần theo điều kiện, cách biến nhận giá trị và đường đi của dữ liệu để hiểu nguồn gốc khó bảo trì. Chỉ chọn refactoring khi đã xác định được trách nhiệm, quy tắc nghiệp vụ và hành vi cần bảo toàn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đọc một phương thức dài theo **luồng điều khiển** (control flow), phân biệt các nhánh loại trừ nhau, các điều kiện lồng nhau và đường đi thoát sớm.
2. Truy vết **biến tạm** qua nơi khai báo, gán lại, sử dụng và phạm vi sống; nhận ra những tên biến hoặc trạng thái trung gian che khuất ý nghĩa.
3. Vẽ **luồng dữ liệu** (data flow) từ input qua các bước biến đổi đến output và tác dụng phụ; phát hiện phụ thuộc ẩn và thứ tự xử lý quan trọng.
4. Đặt giả thuyết về **Long Method** mà không mặc định “nhiều dòng” hoặc “nhiều nhánh” là lỗi thiết kế.
5. Dùng test, dữ liệu biên và kịch bản thay đổi để áp dụng **guard clause**, **Extract Method**, biến bất biến, bảng quyết định hoặc tách trách nhiệm khi phù hợp.

## 1. Đọc Long Method qua ba góc nhìn

Một phương thức dài có thể khó hiểu vì phải giữ cùng lúc quá nhiều thông tin. Trong thực tế, ba nguồn gánh nặng thường gắn với nhau:

| Góc nhìn | Câu hỏi chẩn đoán | Dấu hiệu thường gặp |
| --- | --- | --- |
| **Luồng điều khiển** | Những nhánh nào có thể chạy? Điều kiện nào phải đúng để đến một dòng? | Nhiều tầng **if/else**, vòng lặp chứa điều kiện, **break/continue/return** ở vị trí khó nhìn, nhánh xử lý lỗi trộn với đường chính. |
| **Biến tạm và trạng thái** | Một biến có giá trị gì tại thời điểm được đọc? Ai đã gán nó? | **let** bị gán lại ở nhiều nhánh, biến cờ điều khiển, một biến kiêm nhiều vai trò, phạm vi sống dài. |
| **Luồng dữ liệu và tác dụng phụ** | Giá trị đầu ra phụ thuộc vào những input nào? Bước nào đọc/ghi trạng thái ngoài? | Tính lại cùng giá trị, truyền nhiều dữ liệu trung gian, gọi I/O xen kẽ phép tính, kết quả phụ thuộc thứ tự. |

Ba góc nhìn này phải được kết hợp. Ví dụ, nhánh **if (customer.vip)** không khó chỉ vì có điều kiện; nó khó khi thay đổi một **discount** đã bị sửa ở ba nơi, rồi giá trị đó lại được dùng để giới hạn coupon và ghi database mà không có điểm kiểm tra rõ.

**Long Method là một code smell, không phải kết luận.** Phương thức dài có thể biểu diễn thuật toán thống nhất hoặc một luồng nghiệp vụ bắt buộc. Refactoring có giá trị khi giúp người bảo trì hiểu đường đi, thay đổi chính sách đúng nơi và kiểm chứng được hành vi, chứ không chỉ giảm số dòng.

### 1.1. Phân biệt độ phức tạp bắt buộc với độ phức tạp do cách viết

Giả sử ứng dụng cần phân biệt khách nội địa/quốc tế, giao thường/giao nhanh và có/không có coupon. Những trường hợp đó có thể là **quy tắc bắt buộc**; tách hàm không khiến chúng biến mất.

Tuy nhiên, cùng một giá trị **total** bị cập nhật tại nhiều nơi, hoặc chính sách giao hàng bị lẫn với thao tác gửi email, là những lựa chọn **tổ chức mã** cần xem lại. Câu hỏi không phải “có bao nhiêu if?” mà là: **“Các nhánh có giải thích được bằng quy tắc nghiệp vụ và có một nơi sở hữu rõ ràng không?”**

## 2. Phân tích nhánh lồng nhau: phải biết điều kiện nào đang có hiệu lực

Mỗi khi đi sâu vào một nhánh **if**, người đọc cần nhớ thêm một điều kiện đúng. Vòng lặp và xử lý lỗi có thể làm gánh nặng tăng tiếp. Để xác định chính xác một đường đi, hãy ghi lại **điều kiện tiền đề** cho nhánh đó.

Ví dụ:

~~~typescript
type ShippingOrder = {
  status: "PAID" | "PENDING";
  items: unknown[];
  address: { isSupported: boolean };
  pickupAtStore?: boolean;
};

function canShip(order: ShippingOrder): boolean {
  if (order.status === "PAID") {
    if (order.items.length > 0) {
      if (order.address.isSupported) {
        return true;
      }
    }
  }
  return false;
}
~~~

Để đến **return true**, cả ba điều kiện phải đúng:

~~~text
status == PAID
    AND items.length > 0
    AND address.isSupported == true
~~~

Đường đi thất bại có thể nằm tại bất kỳ điều kiện nào. Nếu mục tiêu chỉ là kiểm tra đủ điều kiện và không cần thêm thao tác theo từng nhánh, có thể biểu diễn bằng điều kiện đặt tên hoặc **guard clause**:

~~~typescript
function canShip(order: ShippingOrder): boolean {
  if (order.status !== "PAID") return false;
  if (order.items.length === 0) return false;
  if (!order.address.isSupported) return false;

  return true;
}
~~~

Hai cách cho cùng kết quả boolean với cùng input và các phép kiểm tra thuần. Cách thứ hai làm rõ ba điều kiện loại trừ trước khi tới kết quả chính. Nhưng **guard clause không phải quy tắc bắt buộc**: một cây điều kiện ngắn, có hai nhánh nghiệp vụ cân xứng hoặc một bảng trạng thái rõ vẫn có thể dễ đọc hơn nhiều lần **return**.

### 2.1. Tìm đường đi chính và các trường hợp thoát

Với hàm nhiều nhánh, có thể bắt đầu từ bảng sau:

| Vị trí kiểm tra | Nếu đúng | Nếu sai | Ảnh hưởng đến các bước sau |
| --- | --- | --- | --- |
| Đơn đã thanh toán? | Được xét tiếp. | Trả về không đủ điều kiện. | Không được thực hiện giao hàng cho đơn chưa thanh toán. |
| Có mặt hàng? | Được xét tiếp. | Trả về không đủ điều kiện. | Không cần gọi phí vận chuyển cho đơn rỗng. |
| Địa chỉ được hỗ trợ? | Trả về đủ điều kiện. | Trả về không đủ điều kiện. | Điều kiện này không nên bị bỏ qua khi sửa nhánh phía trên. |

Bảng nêu **đường đi**, không tự khẳng định đây là chính sách đúng cho mọi sản phẩm. Trong hệ thống thật, trạng thái “đã thanh toán”, khả năng giao hàng và cách xử lý đơn không có hàng phải được xác nhận qua yêu cầu.

### 2.2. Thứ tự điều kiện có thể quyết định hành vi

Không phải lúc nào việc đảo hai **if** cũng vô hại. Xem hai kiểm tra:

~~~typescript
if (order.status !== "DRAFT") return "NOT_DRAFT";
if (order.items.length === 0) return "EMPTY_ORDER";
~~~

Nếu đơn vừa không ở trạng thái nháp vừa rỗng, kết quả là **NOT_DRAFT**. Đảo thứ tự sẽ trả về **EMPTY_ORDER**, tức thay đổi hành vi mà người dùng hoặc test có thể quan sát.

Thứ tự còn quan trọng khi có **short-circuit**:

~~~typescript
if (order.coupon && order.coupon.active) {
  // Chỉ truy cập active sau khi xác nhận coupon tồn tại.
}
~~~

Viết lại thành **order.coupon.active && order.coupon** có thể gây lỗi khi coupon không tồn tại. Tương tự, việc đưa lệnh gọi API, log hoặc thao tác ghi ra khỏi một nhánh có thể khiến nó chạy trên đường đi trước đây không chạy.

### 2.3. Có thể giản lược điều kiện mà vẫn làm sai phạm vi

Đoạn sau không tương đương với phiên bản chỉ dùng toán tử OR nếu ý nghĩa của việc kiểm tra phụ thuộc trạng thái:

~~~typescript
if (order.status === "PAID") {
  if (order.address.isSupported || order.pickupAtStore) {
    return "READY";
  }
}
return "WAITING";
~~~

Điều kiện **PAID** bảo vệ cả hai lựa chọn giao hàng hoặc nhận tại cửa hàng. Nếu vô tình đổi thành **status === "PAID" && address.isSupported || pickupAtStore**, do thứ tự ưu tiên toán tử, trường hợp nhận tại cửa hàng có thể trả **READY** ngay cả khi chưa thanh toán. Nên dùng ngoặc hoặc biến mang tên nghiệp vụ để giữ rõ phạm vi.

## 3. Biến tạm: vai trò, vòng đời và các lần gán

Biến tạm không phải smell tự thân. Biến tên rõ có thể giúp chia một phép tính khó thành những bước người đọc theo dõi được. Vấn đề xuất hiện khi **không thể trả lời nhanh biến hiện đang chứa gì và vì sao**.

### 3.1. Nhận diện các vai trò khác nhau

| Vai trò của biến | Ví dụ | Điều cần kiểm tra |
| --- | --- | --- |
| **Input/parameter** | **order**, **customerId** | Có bị sửa ngoài ý muốn? Có phải dữ liệu đã được xác thực? |
| **Tích lũy** | **subtotal += item.price * item.qty** | Điểm khởi tạo, số vòng lặp, tràn số và phạm vi hợp lệ. |
| **Kết quả trung gian** | **vipDiscount**, **remainingSubtotal** | Tên có mô tả ý nghĩa? Có bị tính lại hoặc đổi vai trò không? |
| **Cờ điều khiển** | **isValid**, **shouldContinue**, **hasError** | Có đang thay thế các đường trả về rõ ràng bằng trạng thái khó theo dõi? |
| **Giá trị được chốt** | **approvedAmount**, **finalQuote** | Có bị thay đổi sau khi phát sinh giao dịch hoặc thông báo không? |
| **Giá trị suy ra** | **total = subtotal - discount + shipping** | Có thể tính tại một điểm duy nhất, gần nơi sử dụng không? |

Một biến **let total = 0** được gán trong nhiều nhánh có thể khiến người đọc phải nhớ nó nhận giá trị từ đường đi nào. Khi mỗi nhánh trả về trực tiếp hoặc khi kết quả được tính từ các biến **const** mang ý nghĩa nghiệp vụ, bài toán dễ kiểm chứng hơn.

### 3.2. Chuỗi phụ thuộc ngầm giữa những biến tạm

Xem phép tính giảm giá sau:

~~~typescript
let discount = 0;

if (order.isVip) {
  discount += Math.floor(subtotal * 0.1);
}

if (order.coupon?.active) {
  discount += Math.min(
    order.coupon.amountVnd,
    Math.max(0, subtotal - discount)
  );
}
~~~

Ở nhánh coupon, biến **discount** không còn là một giá trị độc lập; nó **đã chứa kết quả của chính sách VIP**. Thứ tự hai nhánh là một phần của quy tắc: coupon bị giới hạn bởi số tiền còn lại **sau** giảm giá VIP. Nếu đưa nhánh coupon lên trước hoặc gán **discount = ...** thay vì **+=**, kết quả có thể thay đổi.

Một cách diễn đạt rõ hơn, khi đây đúng là thứ tự nghiệp vụ đã xác nhận:

~~~typescript
const vipDiscountVnd = order.isVip
  ? Math.floor(subtotalVnd * 0.1)
  : 0;

const remainingAfterVipVnd = Math.max(
  0,
  subtotalVnd - vipDiscountVnd
);

const couponDiscountVnd = order.coupon?.active
  ? Math.min(order.coupon.amountVnd, remainingAfterVipVnd)
  : 0;

const totalDiscountVnd = vipDiscountVnd + couponDiscountVnd;
~~~

Ở đây, **const** chỉ ngăn **gán lại biến**; nó không tự làm một object trở thành bất biến sâu. Quan trọng hơn, tên mới làm rõ hai bước và việc giới hạn coupon.

### 3.3. Những dấu hiệu cần xem kỹ

- **Một tên, nhiều ý nghĩa:** **amount** lúc đầu là tổng trước giảm giá, sau đó là số phải thu.
- **Phạm vi sống quá dài:** **statusMessage** được khai báo ở đầu hàm, gán rải rác rồi mới đọc ở cuối.
- **Cờ kép có thể mâu thuẫn:** **isValid**, **hasError** và **shouldSave** cùng được cập nhật ở nhiều nhánh.
- **Biến dùng trước khi được gán hợp lệ:** việc đi qua một nhánh mới có thể khiến giá trị mặc định **0**, **undefined** hoặc dữ liệu cũ được sử dụng.
- **Alias và object mutable:** hai biến trỏ tới cùng một object; gán **quote.total = ...** thông qua một tham chiếu có thể âm thầm ảnh hưởng nơi khác.
- **Tên che điều kiện:** **temp**, **result2**, **data** khiến người đọc phải tự đoán ý nghĩa, đặc biệt khi scope dài.

Không cần biến mọi phép toán thành một hàm hoặc **const** riêng. Chỉ tạo tên trung gian khi nó **giải thích một khái niệm có giá trị**, giúp debug hoặc tách bước có thể kiểm chứng.

## 4. Luồng dữ liệu: đầu ra được hình thành như thế nào?

**Control flow** trả lời “bước nào chạy?”. **Data flow** trả lời “giá trị này đến từ đâu và được dùng ở đâu?”. Với Long Method, một sơ đồ data flow đơn giản thường lộ ra phụ thuộc mà nhìn theo thụt lề chưa thấy.

Ví dụ luồng tính tiền đơn hàng:

~~~mermaid
flowchart LR
  A["order.items"] --> B["subtotal"]
  B --> C["vipDiscount"]
  B --> D["couponCap"]
  C --> D
  D --> E["couponDiscount"]
  C --> F["totalDiscount"]
  E --> F
  A2["order.destination"] --> G["shipping"]
  A3["order.express"] --> G
  B --> H["total"]
  F --> H
  G --> H
  H --> I["Quote"]
~~~

Sơ đồ cho thấy **couponDiscount** phụ thuộc vào **vipDiscount**, còn phí giao hàng phụ thuộc điểm đến và lựa chọn giao nhanh. Khi một yêu cầu đổi giới hạn coupon, phải kiểm tra đường **subtotal → vipDiscount → couponCap → couponDiscount**, chứ không chỉ tìm mọi chỗ xuất hiện tên **coupon**.

### 4.1. Bảng nguồn–đích của dữ liệu

| Giá trị | Nguồn | Phép biến đổi | Nơi tiêu thụ |
| --- | --- | --- | --- |
| **subtotalVnd** | Danh sách sản phẩm, đơn giá, số lượng. | Cộng tiền từng dòng. | Giảm VIP, giới hạn coupon, tổng cuối. |
| **vipDiscountVnd** | Subtotal và tư cách VIP. | 10% làm tròn xuống trong ví dụ. | Giới hạn coupon, tổng giảm. |
| **couponDiscountVnd** | Coupon đang hiệu lực và số còn lại sau VIP. | Lấy mức nhỏ hơn của giá trị coupon và phần còn lại. | Tổng giảm. |
| **shippingVnd** | Điểm đến, giao nhanh hay thường. | Chọn một trong các mức phí. | Tổng cuối. |
| **totalVnd** | Subtotal, tổng giảm và phí giao. | Chặn tiền hàng sau giảm xuống tối thiểu 0, cộng phí. | Kết quả báo giá. |

Hãy xem những phép biến đổi này có **thực sự thuộc cùng một chính sách** hay đang trộn quy tắc giá, vận chuyển và ghi nhận giao dịch. Bảng là công cụ để đặt giả thuyết, không tự quyết định cấu trúc lớp.

### 4.2. Lần theo định nghĩa và lần sử dụng (definition–use)

Với một biến khó hiểu, đánh dấu:

1. **Nơi tạo hoặc gán**: biến nhận giá trị nào, trong điều kiện nào?
2. **Nơi gán lại**: đường đi nào có thể thay đổi nó trước khi sử dụng?
3. **Nơi đọc**: phép tính hay tác dụng phụ nào tiêu thụ giá trị?
4. **Điều kiện chi phối**: các đoạn có thể chạy cùng nhau hay loại trừ nhau?
5. **Phạm vi sống**: có thể giới hạn biến vào một khối ngắn hơn không?

Nếu biến đầu ra có thể phụ thuộc vào hàng loạt giá trị được gán ở các nhánh khác nhau, hãy thử đặt tên cho mỗi phần của phép tính. Nhưng với vòng lặp tích lũy như **sum += price**, một biến mutable cục bộ có thể là mô hình đơn giản và phù hợp nhất.

## 5. Ví dụ xuyên suốt: một hàm báo giá nhiều nhánh và biến tạm

Ví dụ TypeScript sau dùng quy tắc **giả định** để tập trung vào cách chẩn đoán:

- Chỉ báo giá đơn ở trạng thái **DRAFT**; ưu tiên lỗi **NOT_DRAFT** nếu đơn đồng thời chưa ở DRAFT và rỗng.
- Đơn phải có ít nhất một sản phẩm.
- Thành viên VIP được giảm 10% subtotal, làm tròn xuống.
- Coupon đang hoạt động được giảm thêm, nhưng không vượt phần tiền còn lại sau giảm VIP.
- Phí giao tại Việt Nam: thường **25.000 đồng**, nhanh **50.000 đồng**. Giao quốc tế: thường **150.000 đồng**, nhanh **200.000 đồng**.
- Tổng tiền hàng sau giảm không âm; sau đó cộng phí giao. Mã minh họa giả định giá và số lượng là dữ liệu hợp lệ, số tiền theo đơn vị đồng.

Các mức phí và chính sách chỉ phục vụ bài học; không khẳng định chúng là chính sách của một hệ thống có thật.

### 5.1. Mã ban đầu: đường đi chính nằm sâu

~~~typescript
type OrderItem = {
  unitPriceVnd: number;
  quantity: number;
};

type Order = {
  status: "DRAFT" | "CONFIRMED";
  items: OrderItem[];
  isVip: boolean;
  coupon?: { active: boolean; amountVnd: number };
  destination: "VN" | "INTERNATIONAL";
  express: boolean;
};

type Quote = {
  accepted: boolean;
  reason?: "NOT_DRAFT" | "EMPTY_ORDER";
  subtotalVnd: number;
  discountVnd: number;
  shippingVnd: number;
  totalVnd: number;
};

function quoteOrderBefore(order: Order): Quote {
  let subtotal = 0;
  let discount = 0;
  let shipping = 0;
  let total = 0;
  let reason: Quote["reason"];

  if (order.status === "DRAFT") {
    if (order.items.length > 0) {
      for (const item of order.items) {
        subtotal += item.unitPriceVnd * item.quantity;
      }

      if (order.isVip) {
        discount += Math.floor(subtotal * 0.1);
      }

      if (order.coupon) {
        if (order.coupon.active) {
          discount += Math.min(
            order.coupon.amountVnd,
            Math.max(0, subtotal - discount)
          );
        }
      }

      if (order.destination === "VN") {
        if (order.express) {
          shipping = 50_000;
        } else {
          shipping = 25_000;
        }
      } else {
        if (order.express) {
          shipping = 200_000;
        } else {
          shipping = 150_000;
        }
      }

      total = Math.max(0, subtotal - discount) + shipping;
    } else {
      reason = "EMPTY_ORDER";
    }
  } else {
    reason = "NOT_DRAFT";
  }

  if (reason) {
    return {
      accepted: false,
      reason,
      subtotalVnd: 0,
      discountVnd: 0,
      shippingVnd: 0,
      totalVnd: 0
    };
  }

  return {
    accepted: true,
    subtotalVnd: subtotal,
    discountVnd: discount,
    shippingVnd: shipping,
    totalVnd: total
  };
}
~~~

**Quan sát được:**

1. Hai điều kiện kiểm tra hợp lệ tạo tầng lồng ngay đầu; nhánh tính tiền nằm sâu bên trong.
2. Coupon chứa thêm điều kiện **if** lồng; phí vận chuyển chứa bốn lá của cây quyết định.
3. **discount** lần lượt chứa 0, giảm VIP rồi giảm VIP cộng coupon; ý nghĩa đổi theo thời điểm.
4. **shipping**, **total**, **reason** được khai báo sớm và chỉ có ý nghĩa sau khi đã qua các điều kiện.
5. Khi muốn xác định tiền cuối, người đọc phải lần từ việc gán **subtotal** qua hai nhánh giảm giá, chọn phí, rồi quay về nhánh **if (reason)** ở cuối.

Những điều trên tạo giả thuyết rằng **Long Method đang làm khó theo dõi**. Chưa đủ để kết luận cần **Extract Class**, vì toàn bộ hàm vẫn có thể chỉ là một phép tính báo giá thống nhất.

### 5.2. Chẩn đoán bằng đường đi và bảng quyết định

Trước khi viết lại, dựng bảng hành vi:

| Tình huống | Giá trị cần trả | Chú ý về thứ tự |
| --- | --- | --- |
| **status !== DRAFT**, kể cả đơn rỗng | Không chấp nhận, **NOT_DRAFT**, các tiền đều 0. | Kiểm tra trạng thái được ưu tiên. |
| **DRAFT**, không có item | Không chấp nhận, **EMPTY_ORDER**, các tiền đều 0. | Chỉ kiểm tra rỗng sau khi trạng thái hợp lệ. |
| DRAFT, có item, VIP, coupon active | Subtotal → giảm VIP → coupon bị giới hạn → chọn phí → total. | Coupon phụ thuộc giảm VIP đã tính. |
| DRAFT, có item, không VIP hoặc coupon inactive | Chỉ áp giảm giá thực sự có hiệu lực. | Coupon inactive không ảnh hưởng total. |
| Giao nội địa/quốc tế, nhanh/thường | Chọn đúng một trong bốn mức phí. | Các nhánh loại trừ nhau theo điểm đến và tốc độ. |

Một đường đi mẫu:

~~~mermaid
flowchart TD
  A["Nhận Order"] --> B{"DRAFT?"}
  B -- "Không" --> C["NOT_DRAFT, tiền bằng 0"]
  B -- "Có" --> D{"Có item?"}
  D -- "Không" --> E["EMPTY_ORDER, tiền bằng 0"]
  D -- "Có" --> F["Tính subtotal"]
  F --> G["Tính giảm VIP"]
  G --> H["Giới hạn coupon theo phần tiền còn lại"]
  H --> I["Tính phí theo điểm đến và tốc độ"]
  I --> J["Tổng tiền và Quote hợp lệ"]
~~~

**Bản chất của bài toán** vẫn có nhiều điều kiện; mục tiêu refactoring là làm đường chính thấy rõ, giữ thứ tự và đặt tên các giá trị trung gian.

### 5.3. Bước một: biến hai nhánh lỗi thành guard clause

Trước tiên, phần đầu của hàm có thể đổi thành:

~~~typescript
if (order.status !== "DRAFT") {
  return rejectedQuote("NOT_DRAFT");
}
if (order.items.length === 0) {
  return rejectedQuote("EMPTY_ORDER");
}

// Phần tính báo giá chỉ còn chạy cho Order hợp lệ.
~~~

Nếu dùng helper, cần đảm bảo **rejectedQuote** tạo đúng cấu trúc trước đây, với các khoản tiền bằng 0. Đặc biệt, **không đảo hai guard** vì trường hợp trạng thái sai và đơn rỗng phải giữ lý do **NOT_DRAFT**.

### 5.4. Bước hai: đặt tên cho các giai đoạn dữ liệu

Ví dụ sau thể hiện đích refactoring tối thiểu. Các kiểu **Order** và **Quote** đã được khai báo ở đoạn 5.1:

~~~typescript
function rejectedQuote(reason: "NOT_DRAFT" | "EMPTY_ORDER"): Quote {
  return {
    accepted: false,
    reason,
    subtotalVnd: 0,
    discountVnd: 0,
    shippingVnd: 0,
    totalVnd: 0
  };
}

function calculateSubtotalVnd(items: OrderItem[]): number {
  return items.reduce(
    (sum, item) => sum + item.unitPriceVnd * item.quantity,
    0
  );
}

function calculateShippingVnd(
  destination: Order["destination"],
  express: boolean
): number {
  if (destination === "VN") {
    return express ? 50_000 : 25_000;
  }
  return express ? 200_000 : 150_000;
}

function quoteOrderAfter(order: Order): Quote {
  if (order.status !== "DRAFT") {
    return rejectedQuote("NOT_DRAFT");
  }
  if (order.items.length === 0) {
    return rejectedQuote("EMPTY_ORDER");
  }

  const subtotalVnd = calculateSubtotalVnd(order.items);

  const vipDiscountVnd = order.isVip
    ? Math.floor(subtotalVnd * 0.1)
    : 0;

  const remainingAfterVipVnd = Math.max(
    0, subtotalVnd - vipDiscountVnd
  );

  const couponDiscountVnd = order.coupon?.active
    ? Math.min(order.coupon.amountVnd, remainingAfterVipVnd)
    : 0;

  const discountVnd = vipDiscountVnd + couponDiscountVnd;
  const shippingVnd = calculateShippingVnd(
    order.destination,
    order.express
  );
  const totalVnd = Math.max(0, subtotalVnd - discountVnd)
    + shippingVnd;

  return {
    accepted: true,
    subtotalVnd,
    discountVnd,
    shippingVnd,
    totalVnd
  };
}
~~~

**Thay đổi về khả năng đọc:**

- Hai trường hợp từ chối nằm ở đầu, đường xử lý thành công không còn lồng sâu.
- Hàm tính **subtotal** và **shipping** có tên mô tả một phép tính độc lập; chúng có thể test riêng.
- Các biến **vipDiscountVnd**, **remainingAfterVipVnd** và **couponDiscountVnd** mô tả chính xác chuỗi phụ thuộc dữ liệu.
- Không có **let discount** bị tích lũy qua nhiều nhánh; phép cộng tổng giảm giá xuất hiện tại một vị trí.
- Mã vẫn giữ các quy tắc về trạng thái, giới hạn coupon, thứ tự tính và chọn phí.

**Giới hạn:** Chưa có bằng chứng rằng phí giao và chính sách giảm giá cần hai class riêng. Với yêu cầu hiện tại, helper/hàm thuần có thể đủ. Nếu lịch sử thay đổi cho thấy nhiều thành phần cùng cần tính phí, có thể cân nhắc chuyển chính sách tới mô-đun/domain service có chủ sở hữu phù hợp, tránh sao chép **calculateShippingVnd**.

### 5.5. Bước ba: kiểm tra sự tương đương bằng dữ liệu cụ thể

| Ca kiểm tra | Input quan trọng | Kết quả mong đợi |
| --- | --- | --- |
| Trạng thái sai ưu tiên hơn đơn rỗng | **CONFIRMED**, **items=[]**. | **NOT_DRAFT**; subtotal, giảm, phí và tổng bằng 0. |
| Đơn rỗng | **DRAFT**, **items=[]**. | **EMPTY_ORDER**, các khoản tiền bằng 0. |
| VIP và coupon | DRAFT, subtotal 300.000, VIP, coupon active 50.000, VN express. | VIP 30.000 + coupon 50.000; phí 50.000; tổng **270.000**. |
| Coupon vượt tiền còn lại | DRAFT, subtotal 100.000, không VIP, coupon active 200.000, VN thường. | Coupon chỉ giảm 100.000; phí 25.000; tổng **25.000**. |
| Coupon không hoạt động | DRAFT, subtotal 100.000, coupon inactive, VN thường. | Giảm 0; phí 25.000; tổng **125.000**. |
| Giao quốc tế nhanh | DRAFT, subtotal 100.000, không giảm, INTERNATIONAL express. | Phí 200.000; tổng **300.000**. |

Để tránh tình cờ thay đổi hành vi, có thể dùng **characterization test** so sánh kết quả trước/sau trong phạm vi input hợp lệ:

~~~typescript
import { describe, expect, it } from "vitest";

describe("quoteOrder refactoring", () => {
  const sampleItems = [
    { unitPriceVnd: 100_000, quantity: 2 },
    { unitPriceVnd: 100_000, quantity: 1 }
  ];

  const baseOrder: Order = {
    status: "DRAFT",
    items: sampleItems,
    isVip: false,
    destination: "VN",
    express: false
  };

  const examples: Order[] = [
    { ...baseOrder, status: "CONFIRMED", items: [] },
    { ...baseOrder, items: [] },
    {
      ...baseOrder,
      isVip: true,
      express: true,
      coupon: { active: true, amountVnd: 50_000 }
    },
    {
      ...baseOrder,
      items: [{ unitPriceVnd: 100_000, quantity: 1 }],
      coupon: { active: true, amountVnd: 200_000 }
    },
    {
      ...baseOrder,
      destination: "INTERNATIONAL",
      express: true
    },
    {
      ...baseOrder,
      coupon: { active: false, amountVnd: 500_000 }
    }
  ];

  it.each(examples)("keeps observable quote behavior", (order) => {
    expect(quoteOrderAfter(order)).toEqual(quoteOrderBefore(order));
  });

  it("applies VIP discount before coupon and charges shipping", () => {
    const quote = quoteOrderAfter(examples[2]);
    expect(quote).toEqual({
      accepted: true,
      subtotalVnd: 300_000,
      discountVnd: 80_000,
      shippingVnd: 50_000,
      totalVnd: 270_000
    });
  });
});
~~~

Các mẫu trên chứng minh các ca được liệt kê, **không chứng minh tương đương với mọi input**. Với hệ thống thật cần kiểm thử ranh giới VIP/coupon, giá trị tối đa, làm tròn, dữ liệu thiếu hoặc sai kiểu và những tình huống được phép bởi hợp đồng. Nếu thấy hành vi cũ sai nghiệp vụ, hãy ghi nhận yêu cầu sửa lỗi riêng, tránh sửa lẫn khi đang refactor.

## 6. Phân biệt “nhiều nhánh” với “khó theo dõi”

**Cyclomatic complexity** thường giúp ước lượng số đường đi độc lập cần xem xét; **cognitive complexity** tập trung vào gánh nặng theo dõi điều kiện lồng nhau. Hai chỉ số có thể đánh dấu đoạn mã đáng xem, nhưng không nói đầy đủ vì sao khó sửa.

Một phương thức có mười nhánh điều khiển máy trạng thái rõ, test tốt có thể ít rủi ro hơn một phương thức chỉ ba nhánh nhưng cập nhật biến toàn cục, gọi API không kiểm soát và phụ thuộc lịch sử gọi trước đó.

Khi đánh giá, kết hợp:

| Dấu hiệu/chỉ số | Giúp nhìn thấy | Không chứng minh |
| --- | --- | --- |
| **Số tầng lồng nhau** | Người đọc cần nhớ bao nhiêu điều kiện đồng thời. | Điều kiện đó thừa hoặc sai. |
| **Cyclomatic complexity** | Mức phân nhánh của cấu trúc điều khiển, nhu cầu test các đường đi. | Tự động cần tách class. |
| **Cognitive complexity** | Mức khó theo dõi luồng điều khiển theo quy tắc công cụ. | Mọi chi phí hiểu dữ liệu, I/O hoặc phụ thuộc giữa file. |
| **Số lần gán lại một biến** | Đường đi nào có thể ảnh hưởng giá trị biến. | Biến mutable là sai; biến tích lũy trong vòng lặp có thể hợp lý. |
| **Phạm vi sống của biến** | Khoảng cách từ tạo giá trị đến sử dụng. | Phạm vi ngắn luôn tốt hơn biểu diễn rõ bằng tên. |
| **Số nguồn dữ liệu và tác dụng phụ** | Thành phần nào làm phép tính khó tái hiện, test hoặc tách riêng. | Phải bỏ I/O vốn thuộc trách nhiệm của use case. |
| **Churn, bug và thời gian sửa** | Đoạn nào thay đổi thường xuyên và có rủi ro thực tế. | Một số đo đơn lẻ có thể giải thích nguyên nhân thiết kế. |

### 6.1. Tổ hợp nhánh có thể tăng nhanh nhưng không nên test máy móc mọi tổ hợp

Trong ví dụ, trạng thái đơn, có/không có item, VIP, coupon active, điểm đến và giao nhanh tạo nhiều tổ hợp input. Tuy nhiên:

- Với đơn không hợp lệ, các nhánh tính tiền **không chạy**; nhiều tổ hợp trùng kết quả.
- Không phải mọi kết hợp đều khả thi theo hợp đồng nghiệp vụ.
- Những ranh giới nguy hiểm như coupon chạm giới hạn và mức làm tròn VIP cần test riêng, dù số tổ hợp tổng không lớn.

Vì vậy, ưu tiên **mỗi đường quyết định có ý nghĩa**, các ca biên, mối tương tác giữa chính sách và những trường hợp từng gây lỗi. Pairwise testing có thể hỗ trợ khi có nhiều biến độc lập nhưng không thay thế test bất biến, thứ tự và lỗi hệ thống.

## 7. Khi luồng dữ liệu đi qua I/O: cần thận trọng hơn

Một Long Method xử lý nghiệp vụ thật thường không chỉ tính toán. Nó còn cập nhật database, gọi gateway, gửi sự kiện hoặc ghi audit. Lúc này, **thứ tự tác dụng phụ** có thể là một phần hành vi.

Ví dụ minh họa:

~~~typescript
async function placeOrder(order: Order): Promise<void> {
  const quote = quoteOrderAfter(order);
  if (!quote.accepted) return;

  await inventory.reserve(order.items);
  await payment.charge(order, quote.totalVnd);
  await orders.markPaid(order);
  await events.publish("OrderPaid", { totalVnd: quote.totalVnd });
}
~~~

Đoạn mã này **không phải quy trình giao dịch hoàn chỉnh**; các đối tượng phụ thuộc được giả định. Nó thể hiện chuỗi bước mà việc di chuyển tùy tiện có thể đổi hành vi:

- Chuyển **payment.charge** lên trước **inventory.reserve** có thể thu tiền khi không còn hàng.
- Chuyển **events.publish** lên trước khi lưu trạng thái có thể phát thông báo thành công trong khi ghi dữ liệu thất bại.
- Chạy nhiều lệnh **Promise.all** không hợp lý có thể phá phụ thuộc thứ tự.
- Đưa lời gọi API vào một helper tính tiền khiến helper có tác dụng phụ ẩn, khó viết unit test.

Trong hệ thống phân tán thực, cần giải pháp nhất quán giao dịch, idempotency, retry hoặc outbox phù hợp với yêu cầu. Chia nhỏ phương thức **không tự giải quyết lỗi đồng thời hay lỗi một phần**. Trước khi refactor, đánh dấu rõ các điểm **đọc/ghi**, transaction boundary, lỗi có thể xảy ra và nghĩa của việc retry.

### 7.1. Phân biệt hàm thuần và hàm điều phối

- **Hàm thuần:** cùng input cho cùng output, không có tác dụng phụ quan sát được; thuận tiện cho test quy tắc và data flow.
- **Hàm điều phối:** sắp xếp các bước có tác dụng phụ theo ràng buộc của use case; có thể cần dài hơn để thể hiện thứ tự rõ ràng.
- **Hàm chuyển đổi dữ liệu:** chuyển giữa các định dạng và kiểu dữ liệu; chỉ nên mang quy tắc nghiệp vụ nếu thực sự là trách nhiệm của nó.

Khi trích xuất, ưu tiên bảo đảm ranh giới này được nhìn thấy. Nhưng đừng tự biến mọi lời gọi I/O thành nhiều service trống rỗng chỉ để phương thức chính ngắn lại.

## 8. Chọn kỹ thuật refactoring theo dấu hiệu đã kiểm chứng

| Tình huống quan sát và bằng chứng | Kỹ thuật có thể phù hợp | Rủi ro cần tránh |
| --- | --- | --- |
| Đường chính bị chôn trong nhiều nhánh kiểm tra lỗi, từng điều kiện độc lập. | **Replace Nested Conditional with Guard Clauses**, **Decompose Conditional**. | Đảo thứ tự ưu tiên lỗi hoặc đưa tác dụng phụ ra khỏi nhánh. |
| Một biểu thức điều kiện khó hiểu nhưng biểu diễn quy tắc có tên rõ. | **Introduce Explaining Variable**, **Extract Method**. | Đặt tên sai ngữ nghĩa hoặc che mất short-circuit cần thiết. |
| Một biến bị gán liên tục ở nhiều nhánh, khiến khó biết giá trị tại điểm đọc. | **Split Temporary Variable**, tách biến theo ý nghĩa, thu hẹp scope. | Thay đổi thứ tự tính hoặc sao chép tính toán tốn kém. |
| Có một phép tính thuần riêng, dễ đặt tên và test. | **Extract Method** hoặc hàm chính sách thuần. | Tạo nhiều hàm một dòng làm người đọc phải nhảy file. |
| Nhiều dữ liệu tạm thật ra tạo thành một khái niệm miền có bất biến. | **Introduce Parameter Object**, **Extract Class**, value object. | Bọc một bó tham số không liên quan thành object khó dùng. |
| Một phương thức chủ yếu áp chính sách của object khác và truy cập sâu dữ liệu của nó. | **Move Method**, đưa về entity hoặc domain service có trách nhiệm. | Chuyển I/O hoặc điều phối vào entity chỉ vì thấy **Feature Envy**. |
| Các nhánh theo loại nghiệp vụ khác nhau, thay đổi độc lập và ngày càng nhiều. | **Strategy**, polymorphism hoặc bảng quyết định khi có biến thể thật. | Thiết kế hierarchy cho những biến thể chưa từng được yêu cầu. |
| Một thay đổi nhỏ làm sửa nhiều bản sao quy tắc ở nhiều module. | Tập trung nguồn quyết định, tách phần điều phối với chính sách. | Gộp các quy tắc chỉ giống cú pháp nhưng khác ngữ nghĩa. |

Những quyết định này cũng cần cân bằng **DRY, KISS, YAGNI**: không sao chép một quy tắc chung gây lệch dữ liệu; giữ cấu trúc đủ đơn giản để người đọc theo dõi; không mở rộng hàng loạt lớp trước khi có yêu cầu chứng minh.

## 9. Quy trình chẩn đoán một Long Method trong code review

Một cách làm có hệ thống thường hiệu quả hơn việc nhìn LOC rồi lập tức tách hàm.

### Bước 1 — Chọn một tình huống thay đổi thực tế

Ví dụ: “Thêm coupon chỉ được áp dụng sau giảm giá VIP” hoặc “Đổi phí giao nhanh quốc tế”. Ghi rõ hành vi mong đợi và những phần được phép thay đổi.

### Bước 2 — Ghi các nhánh và thứ tự ưu tiên

Đánh dấu **if/else**, **switch**, vòng lặp, **throw**, **return**, **break**, **continue**. Viết điều kiện để đến mỗi kết quả quan trọng. Với điều kiện lồng, ghi rõ phép **AND/OR**, short-circuit và cách xử lý input thiếu.

### Bước 3 — Ghi các biến tạm và đường gán–đọc

Với mỗi biến quan trọng, ghi khởi tạo, gán lại, phạm vi và nơi dùng. Nếu biến đổi ý nghĩa qua nhiều bước, xem có thể tách theo vai trò. Với dữ liệu mutable dùng chung, tìm **alias** và trạng thái bị sửa gián tiếp.

### Bước 4 — Đánh dấu nơi đọc/ghi ra ngoài

Phân biệt phép tính thuần với gọi database, service, file, đồng hồ hệ thống, sinh số ngẫu nhiên, sự kiện và log nghiệp vụ. Xác định thứ tự, điều kiện chạy và hành vi khi thất bại.

### Bước 5 — Nêu giả thuyết nguyên nhân và phản chứng

| Giả thuyết | Bằng chứng ủng hộ | Bằng chứng làm yếu |
| --- | --- | --- |
| Các nhánh lỗi đang che luồng chính. | Hầu hết độ lồng đến từ điều kiện loại trừ trước tính toán. | Luồng chính vẫn cần theo một máy trạng thái có cấu trúc lồng hợp lý. |
| Biến tạm bị dùng cho nhiều khái niệm. | **amount** liên tục đổi từ subtotal sang số sau giảm rồi sang tổng có phí. | Biến chỉ là bộ tích lũy nhất quán trong vòng lặp và scope ngắn. |
| Chính sách đang trộn với điều phối I/O. | Đổi quy tắc coupon bắt buộc test controller + database; nhiều nơi tính lại chính sách. | Phương thức chỉ gọi policy rõ ràng và phối hợp các bước thuộc use case. |
| Cần nhiều class để giảm Long Method. | Có nhóm hành vi thay đổi độc lập, sở hữu dữ liệu/phụ thuộc riêng. | Các nhóm cùng một trách nhiệm và tách class chỉ tăng chuyển ngữ cảnh. |

### Bước 6 — Chọn bước nhỏ nhất và bảo toàn hành vi

Tạo characterization test nếu thiếu đặc tả; bắt đầu từ **đặt tên**, **thu hẹp scope**, **guard clause** hoặc **Extract Method** cho phép tính thuần. Chạy test sau mỗi bước có thể kiểm tra. Nếu thực sự tìm thấy nhiều trách nhiệm và lịch sử thay đổi độc lập, lúc đó mới cân nhắc **Move Method/Extract Class**.

### Bước 7 — Đo lại bằng kịch bản ban đầu

Sau refactor, có còn cần theo dõi quá nhiều lần gán một biến không? Đường xử lý thành công đã dễ tìm hơn chưa? Khi đổi một quy tắc, có phải sửa ít nơi **vì cùng một lý do** hơn không? Test có rõ hơn và tác dụng phụ có giữ đúng thứ tự không?

Một hàm giảm 200 xuống 40 dòng chưa đủ chứng minh thành công nếu phải mở 15 file để hiểu, hoặc thời điểm charge/save bị đổi ngoài ý muốn.

## 10. Tình huống đối chiếu: cùng dấu hiệu, cách xử lý khác nhau

### Tình huống A — Nhánh lồng sâu trong parser

**Quan sát:** phương thức parser kiểm tra nhiều trạng thái token, escape và kết thúc chuỗi, có nhiều tầng điều kiện. **Phân tích:** các nhánh có thể chính là ngữ pháp của định dạng; tách thành nhiều hàm nhỏ không có ý nghĩa có thể phá mạch thuật toán.

**Cách tiếp cận:** viết bảng trạng thái, làm rõ điều kiện và tên trạng thái, thêm test cho chuỗi hợp lệ và lỗi, cân nhắc state machine nếu phù hợp. Chỉ trích xuất bước rõ ràng, giữ khả năng đọc diễn tiến thuật toán.

### Tình huống B — Hàm checkout vừa tính giá vừa gửi email

**Quan sát:** Long Method gồm giảm giá, thuế, phí, lưu đơn và gửi thông báo. **Phân tích:** những nhóm này có thể thay đổi theo lý do khác nhau; tính giá là chính sách, còn lưu và gửi là điều phối/tác dụng phụ.

**Cách tiếp cận:** trích xuất các phép tính thuần có test, xác lập nguồn quyết định duy nhất cho giá, giữ transaction và thứ tự I/O trong nơi điều phối thích hợp. Không giả định tách method sẽ tự giải quyết tính nhất quán.

### Tình huống C — Biến **result** đổi kiểu ý nghĩa qua các nhánh

**Quan sát:** **result** lúc là mã HTTP, lúc là tiền hoàn, lúc là thông báo lỗi. **Phân tích:** tên và cách tổ chức dữ liệu làm khó theo dõi, dễ trộn dữ liệu khác miền.

**Cách tiếp cận:** tách thành cấu trúc kết quả có trường **status**, **amountVnd**, **reason**, hoặc kiểu kết quả phân biệt thành công/thất bại khi phù hợp. Đặt tên đúng vai trò, không chỉ đổi **result** thành **result1/result2**.

### Tình huống D — Hàng loạt **return** trong vòng lặp

**Quan sát:** logic kiểm tra item có nhiều **continue**, **break**, **return** xen kẽ. **Phân tích:** mỗi từ khóa có hành vi khác: **continue** chỉ bỏ vòng lặp hiện tại, **break** rời vòng lặp, **return** thoát toàn bộ hàm.

**Cách tiếp cận:** lập bảng điều kiện và mục tiêu từng lệnh thoát; dùng **filter/map/reduce** chỉ nếu làm rõ ý nghĩa và giữ được thứ tự, short-circuit, hiệu năng và tác dụng phụ. Chuyển **return** thành **continue** có thể khiến dữ liệu không hợp lệ bị bỏ qua thay vì từ chối cả yêu cầu.

## 11. Bài tập tự kiểm tra

### Bài 1 — Thứ tự guard clause

Hàm từ chối đơn đã chốt với mã **NOT_DRAFT**, sau đó mới từ chối đơn rỗng với **EMPTY_ORDER**. Một refactor đổi thứ tự hai guard.

**Câu hỏi:** Có phải thay đổi cấu trúc thuần túy không?

**Gợi ý:** Không nhất thiết. Với đơn vừa đã chốt vừa rỗng, mã lỗi thay đổi. Nếu mã lỗi là hành vi công khai, đây là thay đổi quan sát được. Cần test trước và giữ thứ tự trừ khi yêu cầu nghiệp vụ được đổi có chủ đích.

### Bài 2 — Biến tạm phụ thuộc nhau

Đoạn mã:

~~~typescript
let discount = 0;
if (isVip) discount += Math.floor(subtotal * 0.1);
if (hasCoupon) discount += Math.min(couponValue, subtotal - discount);
~~~

**Câu hỏi:** Có thể chuyển nhánh coupon lên trước VIP mà vẫn giữ kết quả không?

**Gợi ý:** Thường không. Giới hạn coupon đang phụ thuộc giá trị **discount** đã chứa giảm VIP. Hãy xác định thứ tự nghiệp vụ, đặt biến riêng cho **vipDiscount** và **couponDiscount**, dùng test với coupon lớn và VIP để chứng minh.

### Bài 3 — Long Method nhưng có chung một trách nhiệm

Một thuật toán duyệt cây có nhiều nhánh theo loại node và nhiều biến tạm phục vụ một lần traversal. Các bước đi cùng nhau, test tốt, không có I/O, hiếm khi thay đổi.

**Câu hỏi:** Có cần **Extract Class** chỉ vì phương thức dài 180 dòng?

**Gợi ý:** Chưa đủ cơ sở. Xem biến và đường đi có rõ, còn chỗ nào dễ sai khi sửa không. Có thể chỉ cần tên tốt hơn, helper cho một bước có ý nghĩa hoặc biểu diễn dữ liệu rõ; tách class khi tìm thấy trách nhiệm/khái niệm độc lập thật sự.

### Bài 4 — Tác dụng phụ thay đổi vị trí

Trong flow đặt hàng, refactor di chuyển **publish("OrderPaid")** lên trước **orders.markPaid(order)** để gom mọi lời gọi API vào một helper.

**Câu hỏi:** Tại sao đây không chắc là refactor bảo toàn hành vi?

**Gợi ý:** Nếu lưu trạng thái thất bại, sự kiện đã được phát trong khi đơn chưa được ghi là thanh toán. Thứ tự I/O và cơ chế giao dịch là một phần quan trọng của hành vi. Cần xác định bất biến, transaction/outbox và test lỗi một phần trước khi đổi.

### Bài 5 — Dùng chỉ số để ra quyết định

Một phương thức có cognitive complexity cao nhưng mô tả bảng phân loại đã xác nhận, chỉ có một điểm thay đổi và đầy đủ test. Một phương thức khác có ít nhánh nhưng sửa một chính sách phải cập nhật bốn chỗ và bị lỗi nhiều lần.

**Câu hỏi:** Nên ưu tiên điều tra nơi nào?

**Gợi ý:** Cân nhắc phương thức có chi phí bảo trì thực tế cao, mức churn và lỗi thường xuyên. Chỉ số complexity giúp tìm điểm khó đọc nhưng không thay thế bằng chứng về trách nhiệm và rủi ro thay đổi.

### Bài 6 — Debug giá trị cuối của biến

Hàm bắt đầu với **fee = 0**, gán **fee = baseFee** trong một nhánh, cộng **remoteSurcharge** trong nhánh khác và cuối cùng gán **fee = fallbackFee** nếu thiếu địa chỉ.

**Câu hỏi:** Bắt đầu điều tra từ đâu, và refactor nào có thể phù hợp?

**Gợi ý:** Vẽ các đường dẫn đến lần đọc **fee**; xem nhánh fallback có ghi đè phụ phí với chủ đích hay do sơ suất. Viết test cho trường hợp thiếu địa chỉ và khu vực xa cùng lúc. Nếu có nhiều ý nghĩa, tách **baseFee**, **remoteSurcharge** và **fallbackDecision** với tên rõ, sau khi đặc tả được xác nhận.

## 12. Mẫu ghi chú phân tích Long Method

Có thể ghi nhanh khi review:

| Mục | Nội dung cần điền |
| --- | --- |
| **Triệu chứng** | Hàm nào dài/khó theo dõi? Có bao nhiêu tầng lồng, biến gán lại hoặc tác dụng phụ? |
| **Kịch bản thay đổi** | Loại yêu cầu nào đang khó sửa hoặc dễ làm hỏng mã? |
| **Luồng điều khiển** | Điều kiện vào đường chính là gì? Thứ tự ưu tiên lỗi, return/continue/break ra sao? |
| **Luồng dữ liệu** | Kết quả cuối phụ thuộc input và giá trị trung gian nào? Nơi nào gán/đọc? |
| **Tác dụng phụ** | Database, API, event, thời gian và trạng thái chung được truy cập khi nào? |
| **Giả thuyết nguyên nhân** | Lồng do yêu cầu thật hay vì trộn trách nhiệm, tên mơ hồ, phạm vi biến dài? |
| **Phản chứng** | Những nhánh có cùng một thuật toán thống nhất, thay đổi cùng nhau và test tốt không? |
| **Bước refactor tối thiểu** | Guard clause, đặt tên, split variable, extract method, hay tách trách nhiệm? |
| **Bảo vệ hành vi** | Test biên, trạng thái sai, thứ tự coupon, lỗi I/O và hành vi cũ nào phải giữ? |
| **Kết quả mong đợi** | Người đọc tìm đường chính, truy vết giá trị và sửa một quy tắc dễ hơn thế nào? |

## Ghi nhớ

- **Nhánh lồng nhau** buộc người đọc nhớ nhiều điều kiện; chỉ làm phẳng khi vẫn giữ thứ tự ưu tiên, short-circuit và các tác dụng phụ.
- **Biến tạm** hữu ích khi đặt tên cho một bước; trở thành rủi ro khi bị dùng cho nhiều ý nghĩa, gán lại ở các nhánh xa nhau hoặc sống quá lâu.
- **Data flow** giúp nhận ra phụ thuộc ẩn: biến nào được tính trước, giá trị nào dùng để giới hạn giá trị khác, kết quả được chốt ở đâu.
- **Long Method không tự chứng minh sai thiết kế.** Kết hợp bối cảnh, lịch sử thay đổi, test và chỉ số để phân biệt độ phức tạp cần thiết với khó khăn do cách tổ chức mã.
- **Refactoring đúng** là thay cấu trúc có kiểm soát, giữ hành vi và giúp luồng điều khiển, dữ liệu, trách nhiệm dễ kiểm chứng hơn.

Khi đọc một hàm quá dài, hãy thử lần lượt trả lời ba câu: **“Điều kiện nào khiến dòng này chạy?”, “Giá trị này được tạo và thay đổi ở đâu?”, “Nếu di chuyển bước này thì hành vi hoặc tác dụng phụ có đổi không?”**. Trả lời được ba câu ấy là nền tảng để chọn refactoring theo nguyên nhân, thay vì chỉ làm hàm ngắn đi.
