# Thiết kế theo hợp đồng và kỳ vọng của bên gọi

Một đoạn mã có thể chạy đúng và vẫn mang dấu hiệu thiết kế chưa tốt: hàm dài, lớp quá nhiều trách nhiệm, logic bị sao chép hoặc thay đổi nhỏ kéo theo sửa nhiều nơi. Khi xử lý **code smell**, mục tiêu không chỉ là làm mã ngắn hơn hoặc chia lại lớp cho đẹp. Cần hiểu trước **bên gọi đang dựa vào những cam kết nào**, bởi một refactoring làm thay đổi hợp đồng có thể khiến toàn hệ thống hỏng dù test đơn vị của đoạn vừa sửa vẫn xanh.

Bài học thuộc chương **Nền tảng thiết kế** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Ta sẽ làm rõ khái niệm thiết kế theo hợp đồng (*Design by Contract*), phân biệt cam kết chính thức với kỳ vọng hình thành trong thực tế, phân tích rủi ro của các code smell như **Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery**, rồi thực hành xác minh bằng ngữ cảnh, test và chỉ số trước khi chọn refactoring.

## 1. Hợp đồng của một thành phần là gì?

Trong lập trình, **hợp đồng** là tập các điều kiện mà bên cung cấp chức năng và bên sử dụng chức năng cần thống nhất. Ở mức hàm, phương thức, API hay module, hợp đồng trả lời ba câu hỏi:

1. **Bên gọi phải bảo đảm điều gì trước khi gọi?** Đó là các *tiền điều kiện* (*preconditions*).
2. **Thành phần được gọi cam kết điều gì sau khi thực hiện?** Đó là các *hậu điều kiện* (*postconditions*) đối với kết quả, lỗi và tác dụng phụ trong trường hợp được xác định.
3. **Điều gì phải luôn đúng về trạng thái hợp lệ của đối tượng hoặc hệ thống?** Đó là các *bất biến* (*invariants*).

Trong cách diễn đạt lý tưởng hóa, nếu tiền điều kiện đúng và trạng thái ban đầu hợp lệ, thành phần phải hoàn tất với các hậu điều kiện đã cam kết, đồng thời duy trì bất biến. Hợp đồng cũng cần nói rõ các chế độ lỗi được phép xảy ra. Khi một tiền điều kiện bị vi phạm, hành vi chỉ được bảo đảm nếu hợp đồng **có quy định rõ** cách xử lý đầu vào không hợp lệ.

Ví dụ, một thao tác giữ chỗ tồn kho có thể có hợp đồng như sau:

| Thành phần hợp đồng | Cam kết minh họa |
| --- | --- |
| Tiền điều kiện | Mã sản phẩm tồn tại; số lượng giữ chỗ là số nguyên dương; mã yêu cầu có định dạng hợp lệ |
| Hậu điều kiện khi thành công | Trả về mã giữ chỗ; số lượng khả dụng giảm đúng số lượng được giữ |
| Hậu điều kiện khi thất bại do thiếu hàng | Trả về lỗi xác định; tồn kho và số giữ chỗ không thay đổi |
| Bất biến | Số lượng đang giữ không âm; tổng khả dụng và đang giữ tuân thủ quy tắc kiểm kê |
| Tính chất xuyên lần gọi | Nếu API quy định *idempotency*, gửi lại cùng mã yêu cầu không tạo thêm một lượt giữ chỗ |

Những điều này chỉ là **một hợp đồng giả định để minh họa**; không thể tự suy ra chúng từ tên phương thức. Phải xác nhận bằng đặc tả, code, test và người sở hữu nghiệp vụ. Chẳng hạn, một hệ thống không hỗ trợ idempotency thì refactoring không được tự ý bổ sung hoặc loại bỏ tính chất đó như thể nó chỉ là thay đổi cấu trúc.

### Hợp đồng không đồng nghĩa với chữ ký hàm

Chữ ký như dưới đây mô tả một phần rất nhỏ của hợp đồng:

~~~ts
function reserveStock(
  sku: string,
  quantity: number,
  requestId: string
): Promise<ReservationResult>;
~~~

Nó **không** tự nói rõ liệu số lượng bằng 0 có hợp lệ, lỗi được trả về hay ném exception, lời hứa có thể bị từ chối (*Promise rejection*) hay không, giữ chỗ có nguyên tử hay không, hoặc gọi lặp có tạo nhiều bản ghi hay không. Tương tự, một kiểu trả về là mảng không thể hiện đầy đủ thứ tự phần tử, quy tắc lọc, việc có sửa mảng đầu vào hay không và quy định về các trường hợp bằng nhau.

Chữ ký, kiểu dữ liệu và tên phương thức là điểm khởi đầu. **Ngữ nghĩa và tác động quan sát được** mới quyết định liệu bên gọi có tiếp tục hoạt động đúng sau khi tái cấu trúc.

## 2. “Kỳ vọng của bên gọi” gồm những gì?

**Bên gọi (caller/consumer)** là bất kỳ mã hoặc hệ thống nào sử dụng một thành phần: hàm trong cùng module, lớp ở module khác, ứng dụng di động, tích hợp bên ngoài, tác vụ nền, bộ xử lý sự kiện hoặc nhóm vận hành. Một thành phần có thể có nhiều nhóm bên gọi với mức phụ thuộc khác nhau.

Khi khảo sát bên gọi, cần phân biệt:

| Loại kỳ vọng | Ví dụ | Cách xử lý trước refactoring |
| --- | --- | --- |
| **Hợp đồng đã công bố** | API trả HTTP 404 cho mã không tồn tại; danh sách được sắp giảm theo ngày tạo | Phải giữ nguyên trong refactoring hoặc xử lý thay đổi có chủ đích và theo phiên bản |
| **Hợp đồng nội bộ được thống nhất** | Hàm không sửa mảng đầu vào; repository luôn trả về theo thứ tự đã định | Kiểm tra caller, test và quy định nhóm; viết test bảo vệ nếu cần |
| **Hành vi thực tế nhưng chưa ghi rõ** | Người dùng đang dựa vào một trường JSON luôn xuất hiện; job dựa vào thứ tự phát sự kiện | Tìm bên phụ thuộc và mức độ sử dụng; không vội coi đó là chi tiết có thể thay đổi |
| **Chi tiết triển khai tình cờ** | Tên biến cục bộ, số hàm private, cách chia file | Thường có thể đổi, miễn không làm hỏng hành vi được cam kết |
| **Kỳ vọng sai hoặc lỗi lịch sử** | Caller dựa vào kết quả không đúng đặc tả | Cần xác minh và tổ chức sửa lỗi hoặc chuyển đổi tương thích riêng, không âm thầm thay trong refactoring |

Không phải mọi quan sát trong phiên bản cũ đều là cam kết vĩnh viễn. Tuy nhiên, một đặc điểm tuy không được ghi tài liệu vẫn có thể là **phụ thuộc thực tế** của hệ thống khác. Trước khi xóa hoặc thay đổi, cần khảo sát ảnh hưởng và có kế hoạch tương thích.

Ngoài giá trị trả về, hãy xác định xem bên gọi có thể dựa vào:

- **Đầu vào và điều kiện hợp lệ:** miền giá trị, quy tắc mặc định, có chấp nhận null/chuỗi rỗng không, cách diễn giải đơn vị và múi giờ.
- **Đầu ra:** định dạng, kiểu, độ chính xác, cách làm tròn, thứ tự danh sách, tính ổn định khi bằng điểm, cấu trúc JSON, trường vắng mặt so với trường mang null.
- **Lỗi:** dạng exception, mã lỗi, mã HTTP, điều kiện retry, thời điểm phát sinh lỗi và việc Promise reject hay trả về kết quả thất bại.
- **Tác dụng phụ:** ghi cơ sở dữ liệu, phát thông điệp, gửi email, cập nhật cache, ghi audit log khi log là một phần hợp đồng.
- **Ràng buộc giao dịch và đồng thời:** thứ tự cập nhật, tính nguyên tử, tính nhất quán, idempotency và điều kiện cạnh tranh.
- **Tính chất phi chức năng được cam kết:** bảo mật, quyền truy cập, giới hạn thời gian, tài nguyên, tính sẵn sàng và khả năng tương thích.

Độ trễ vài mili giây thay đổi không nhất thiết vi phạm hợp đồng, nhưng vượt ngưỡng thời gian đã cam kết hoặc làm thay đổi thứ tự sự kiện có ý nghĩa nghiệp vụ thì có thể vi phạm. **Phải xét phạm vi cam kết thực tế**, không mặc định mọi đặc điểm triển khai đều là bất biến.

## 3. Thiết kế theo hợp đồng giúp phát hiện vấn đề thiết kế như thế nào?

Code smell hướng sự chú ý đến **cách trách nhiệm được tổ chức**. Hợp đồng giúp đặt câu hỏi “ai có quyền yêu cầu điều gì từ ai?”, từ đó đánh giá hướng refactoring mà không gây tác dụng ngoài dự kiến.

| Code smell | Câu hỏi về hợp đồng và bên gọi | Rủi ro khi sửa vội | Hướng điều tra |
| --- | --- | --- | --- |
| **Long Method** | Những bước nào chỉ là triển khai, những bước nào thể hiện cam kết về thứ tự, lỗi và giao dịch? | Tách hàm làm đổi thứ tự tác dụng phụ, trả lỗi khác hoặc bỏ qua nhánh biên | Xem đường đi dữ liệu, caller, test hành vi; cân nhắc Extract Function từng bước |
| **Large Class** | Bất biến nào cần được giữ chung? Bên ngoài đang dùng những phương thức nào? | Extract Class khiến trạng thái chia đôi, bất biến khó bảo vệ hoặc API bị thay | Nhóm phương thức theo trách nhiệm và bất biến; cân nhắc facade hoặc API chuyển tiếp |
| **Duplicate Code** | Hai đoạn giống nhau có thực hiện cùng một **cam kết nghiệp vụ** không? | Gom các quy tắc chỉ giống cú pháp khiến hai bên gọi phụ thuộc lẫn nhau | So đặc tả, dữ liệu biên, lịch sử thay đổi; chỉ trích xuất phần thực sự cùng nghĩa |
| **Feature Envy** | Đối tượng nào sở hữu dữ liệu, chính sách và bất biến? | Move Method làm lộ trạng thái, tăng coupling hoặc chuyển trách nhiệm sai nơi | Khảo sát ngữ nghĩa phương thức, quyền truy cập và hướng phụ thuộc |
| **Shotgun Surgery** | Một hợp đồng thay đổi đang buộc nhiều module cùng sửa vì sao? | Gộp mọi thứ vào một nơi làm mất ranh giới giữa các hợp đồng độc lập | Truy nguyên thay đổi lặp, xác định chủ sở hữu quy tắc, đánh giá contract giữa module |

Ví dụ, một lớp lớn có thể là **aggregate root** cần kiểm soát một bất biến giao dịch. Nếu tách chỉ vì số dòng, ta có thể làm cho những cập nhật vốn nguyên tử trở thành hai thao tác rời rạc. Ngược lại, nếu một lớp vừa tính khuyến mãi, vừa gửi email và vừa lập báo cáo với các lý do thay đổi độc lập, sự phân tách có thể giúp các hợp đồng trở nên rõ ràng.

Điểm quan trọng: **code smell là giả thuyết về rủi ro thiết kế, không phải bằng chứng tự đủ để tái cấu trúc**. Trước khi chọn Extract Function, Extract Class, Move Method hay loại bỏ mã trùng lặp, phải xác nhận đâu là hợp đồng cần giữ và trách nhiệm nào thực sự cần dịch chuyển.

## 4. Ví dụ TypeScript: giữ hợp đồng khi tách hàm

Giả sử một dịch vụ liệt kê các đơn hàng có tổng tiền đạt ngưỡng, sắp theo tổng tiền giảm dần và trả về thông tin tóm tắt. Đây là ví dụ thuần tính toán để làm rõ các chi tiết bên gọi thường phụ thuộc.

**Hợp đồng giả định đã thống nhất:**

1. Đầu vào là một mảng dày đặc các bản ghi dữ liệu đơn giản, mỗi bản ghi có mã định danh và tổng tiền nguyên không âm trong miền số nguyên an toàn của JavaScript; ngưỡng lọc cũng là số nguyên không âm hợp lệ.
2. Chỉ lấy đơn hàng có tổng tiền **lớn hơn hoặc bằng** ngưỡng.
3. Kết quả sắp theo tổng tiền **giảm dần**; nếu hai đơn có tổng bằng nhau, giữ thứ tự ban đầu giữa chúng.
4. Mỗi phần tử kết quả chỉ có hai trường là mã và tổng tiền; không trả lại tham chiếu đến bản ghi đầu vào.
5. Hàm **không sửa đổi** mảng và đối tượng đầu vào; đầu vào rỗng cho kết quả rỗng.

Ví dụ không xác định cách xử lý số âm, NaN, số không nguyên hoặc đối tượng có getter gây tác dụng phụ, bởi chúng không thuộc miền đầu vào đã nêu. Không nên nhân cơ hội refactor để tự ý thêm cơ chế từ chối hoặc làm sạch dữ liệu cho các trường hợp đó nếu chưa có yêu cầu mới.

### Trước khi refactoring

~~~ts
export type Order = Readonly<{
  id: string;
  totalVnd: number;
}>;

export type OrderSummary = Readonly<{
  id: string;
  totalVnd: number;
}>;

export function listQualifiedOrders(
  orders: readonly Order[],
  minTotalVnd: number
): OrderSummary[] {
  const qualified: Order[] = [];

  for (const order of orders) {
    if (order.totalVnd >= minTotalVnd) {
      qualified.push(order);
    }
  }

  qualified.sort((a, b) => b.totalVnd - a.totalVnd);

  const result: OrderSummary[] = [];
  for (const order of qualified) {
    result.push({ id: order.id, totalVnd: order.totalVnd });
  }
  return result;
}
~~~

Hàm này chưa hẳn có **Long Method**, nhưng có ba bước có thể được đặt tên rõ ràng: chọn đơn đủ điều kiện, sắp thứ tự và tạo bản tóm tắt. Nếu thực tế phát triển thêm nhiều quy tắc và các bước này phải thay đổi độc lập, ta có lý do cân nhắc tách chúng.

### Sau khi refactoring

~~~ts
export type Order = Readonly<{
  id: string;
  totalVnd: number;
}>;

export type OrderSummary = Readonly<{
  id: string;
  totalVnd: number;
}>;

function selectQualified(
  orders: readonly Order[],
  minTotalVnd: number
): Order[] {
  return orders.filter((order) => order.totalVnd >= minTotalVnd);
}

function sortByTotalDescending(orders: Order[]): Order[] {
  orders.sort((a, b) => b.totalVnd - a.totalVnd);
  return orders;
}

function toSummary(order: Order): OrderSummary {
  return { id: order.id, totalVnd: order.totalVnd };
}

export function listQualifiedOrders(
  orders: readonly Order[],
  minTotalVnd: number
): OrderSummary[] {
  const qualified = selectQualified(orders, minTotalVnd);
  return sortByTotalDescending(qualified).map(toSummary);
}
~~~

Hàm công khai vẫn tên cũ và có chữ ký cũ. Điều kiện dùng phép so sánh lớn hơn hoặc bằng, không dùng lớn hơn; phép sắp xếp vẫn giảm dần. `filter` tạo mảng mới nên `sort` chỉ thay đổi mảng trung gian, không làm đảo thứ tự mảng do caller truyền vào. `map` tiếp tục tạo các bản tóm tắt mới. Tính ổn định của `Array.prototype.sort` được tiêu chuẩn ECMAScript hiện đại bảo đảm, nên các đơn có tổng tiền bằng nhau giữ được thứ tự tương đối của mảng sau lọc.

Đây là **refactoring có mục tiêu làm rõ trách nhiệm** trên miền đầu vào đã xác định. Nếu một phiên bản “cải tiến” chuyển thành `orders.sort(...)` trước khi lọc, mảng của caller bị sửa, vi phạm hợp đồng. Nếu dùng `>` thay vì `>=`, đơn hàng đúng bằng ngưỡng biến mất. Nếu thêm tiebreak theo `id`, các đơn bằng tổng tiền có thể đổi thứ tự. Cả ba trường hợp đều là thay đổi hành vi, dù kiểu trả về vẫn giống hệt.

### Test bảo vệ điều bên gọi thực sự dùng

Sau khi đã chốt hợp đồng, có thể viết test ở **biên công khai** của hàm (mã minh họa với Vitest):

~~~ts
import { describe, expect, it } from "vitest";
import { listQualifiedOrders } from "./orders";

describe("listQualifiedOrders", () => {
  it("lọc bao gồm ngưỡng và sắp giảm, giữ thứ tự khi bằng tiền", () => {
    const orders = [
      { id: "first", totalVnd: 500_000 },
      { id: "below", totalVnd: 499_999 },
      { id: "highest", totalVnd: 700_000 },
      { id: "second", totalVnd: 500_000 },
    ] as const;

    expect(listQualifiedOrders(orders, 500_000)).toEqual([
      { id: "highest", totalVnd: 700_000 },
      { id: "first", totalVnd: 500_000 },
      { id: "second", totalVnd: 500_000 },
    ]);
  });

  it("không sửa mảng/đối tượng đầu vào hoặc trả lại tham chiếu cũ", () => {
    const order = Object.freeze({ id: "A", totalVnd: 500_000 });
    const orders = Object.freeze([order]);
    const result = listQualifiedOrders(orders, 0);

    expect(orders).toEqual([order]);
    expect(result).toEqual([{ id: "A", totalVnd: 500_000 }]);
    expect(result[0]).not.toBe(order);
  });

  it("trả về danh sách rỗng khi đầu vào rỗng", () => {
    expect(listQualifiedOrders([], 0)).toEqual([]);
  });
});
~~~

Các test không đủ để chứng minh tương đương trên mọi dữ liệu, nhưng kiểm tra được những điều mà bên gọi dựa vào: ngưỡng, thứ tự, xử lý trùng giá, tính bất biến đầu vào và định dạng kết quả. Với thay đổi ở dịch vụ thật, cần bổ sung **contract/integration test** cho serialization, trạng thái lưu trữ, lỗi và tương tác bên ngoài nếu chúng thuộc hợp đồng.

## 5. Hợp đồng không chỉ nằm trong hàm: ví dụ API và phiên bản

Giả sử API công khai có hợp đồng:

~~~http
GET /api/orders?customerId=C42

200 OK
Content-Type: application/json

{
  "orders": [
    { "id": "O100", "totalVnd": 700000 },
    { "id": "O099", "totalVnd": 500000 }
  ]
}
~~~

Chỉ nhìn mã xử lý trong controller, ta có thể muốn “dọn” JSON: đổi `totalVnd` thành `amount`, bỏ trường `orders` bọc ngoài hoặc chuyển sang mã số tiền thập phân. Những thay đổi này có thể hợp lý như một **thiết kế API mới**, nhưng sẽ làm thay đổi hợp đồng của khách hàng đang dùng endpoint. Tương tự, nếu một lỗi trước đây được trả `404` nay được trả `200` với mảng rỗng, client có thể không còn hiển thị thông báo đúng.

Với API dùng chung, một thay đổi tương thích cần được đánh giá theo các chiều:

- **Dữ liệu và lược đồ:** tên và tính bắt buộc của trường, kiểu số/chuỗi, định dạng ngày, null so với vắng mặt.
- **Quy tắc truy vấn:** lọc, sắp xếp, phân trang, cách xử lý dữ liệu bằng nhau, ngưỡng bao gồm/không bao gồm.
- **Tương tác lỗi:** mã HTTP, mã lỗi nghiệp vụ, nội dung retry được hay không.
- **Tác dụng phụ:** số bản ghi tạo mới, sự kiện phát ra, giao dịch, idempotency, cập nhật cache.
- **Vận hành:** quyền truy cập và giới hạn thời gian đã cam kết.

Khi cần thay đổi chủ đích, có thể dùng phiên bản API, thời kỳ chuyển tiếp, trường mới tương thích, thông báo deprecation, migration cho bên gọi hoặc cập nhật consumer trước khi bỏ hợp đồng cũ. Những thao tác đó thuộc **quản lý thay đổi hợp đồng**, chứ không nên được mô tả là refactoring thuần túy.

## 6. Design by Contract và thay thế thành phần

Một lợi ích của hợp đồng là có thể thay một triển khai mà không cần sửa mọi nơi sử dụng nó. Đối với một interface, lớp cơ sở hoặc component được hứa là có thể thay thế cho nhau, nguyên tắc thực hành là:

> Thành phần thay thế phải chấp nhận ít nhất các đầu vào hợp lệ mà bên gọi đã được hứa, và vẫn đáp ứng mọi kết quả, lỗi hay bất biến đã cam kết.

Ví dụ, interface `PaymentGateway` cam kết chấp nhận số tiền nguyên dương trong một khoảng hợp lệ. Nếu một triển khai mới tùy tiện yêu cầu số tiền phải lớn hơn 100.000 đồng, nó đã **thắt chặt tiền điều kiện** và có thể phá các caller từng thanh toán số tiền nhỏ hơn. Nếu triển khai mới trả “thành công” trước khi trạng thái thanh toán đạt điều kiện mà interface cam kết, nó có thể **làm yếu hậu điều kiện**.

Điều này liên hệ với **nguyên lý thay thế Liskov (LSP)**: subtype hoặc thành phần thay thế phải tiếp tục đáp ứng những bảo đảm mà caller của abstraction dựa vào. Không nên áp dụng một công thức cứng nhắc chỉ dựa trên tên kiểu; phải xác định chính xác hợp đồng của abstraction và miền đầu vào được hỗ trợ.

Đặc biệt với **Feature Envy** hoặc **Large Class**, việc chuyển phương thức sang đối tượng khác có thể thay đổi nơi bảo vệ bất biến. Đôi khi cần giữ một phương thức ủy quyền (*delegating method*) tại API cũ để caller tiếp tục gọi được, sau đó mới lên kế hoạch loại bỏ nó nếu thật sự cần.

## 7. Quy trình điều tra hợp đồng trước khi xử lý code smell

### Bước 1 — Xác định biên và người sử dụng

Liệt kê hàm công khai, API, event, lớp tích hợp hoặc tệp dữ liệu chịu ảnh hưởng. Tìm caller trong repository và các consumer bên ngoài nếu có; đọc đặc tả và các test hiện hành. Câu hỏi chính là **ai có thể quan sát thay đổi này?**

Một sơ đồ phụ thuộc đơn giản:

~~~text
Web / Mobile / Batch Job
           |
       API Contract
           |
      OrderService
        /     \
  Repository  Event Publisher
       |           |
   Database    Message Consumer
~~~

Một phép tách trong `OrderService` có thể ảnh hưởng nhiều biên: cấu trúc JSON, dữ liệu lưu, thứ tự gửi sự kiện. Tùy tình huống, không phải biên nào cũng có thể bỏ qua chỉ vì mã sửa nằm trong một hàm private.

### Bước 2 — Lập bản đồ tiền điều kiện, hậu điều kiện, bất biến

Ghi rõ đường đi thành công, lỗi và các trường hợp biên. Kiểm tra nếu có:

1. Đầu vào hợp lệ và không hợp lệ được định nghĩa ra sao.
2. Trạng thái thay đổi tại thời điểm nào, có được rollback khi lỗi không.
3. Thành phần có sửa đối tượng đầu vào, phát sự kiện hoặc gọi dịch vụ khác không.
4. Thứ tự, số lần, tính đồng bộ/bất đồng bộ của những tác động ấy có được bên khác dựa vào không.
5. Các bất biến của miền nghiệp vụ có thể bị phá khi di chuyển logic sang lớp khác không.

Nếu chưa đủ tài liệu, có thể dùng **characterization tests** ghi lại hành vi hiện tại để lập đường cơ sở. Cần phân biệt hành vi thực tế đó với hành vi **đáng ra phải có**; test ghi nhận một bug không có nghĩa bug trở thành yêu cầu đúng.

### Bước 3 — Đặt giả thuyết thiết kế và tìm bằng chứng

Chẳng hạn: “Long Method xử lý đơn hàng gộp tính tiền và gửi sự kiện, khiến thay đổi phí vận chuyển dễ phát sự kiện hai lần”. Để xác minh, kiểm tra lịch sử sửa lỗi, đường đi ngoại lệ, số lần gọi event publisher và test hồi quy. Nếu không có bằng chứng cho cơ chế đó, xem lại giả thuyết trước khi tách.

Đối với **Shotgun Surgery**, quan sát nhiều file cùng thay đổi là điểm bắt đầu, không phải kết luận. Một yêu cầu có thể hợp lý khi phải đổi API schema, migration và UI; cần xác định liệu cùng **một quy tắc nghiệp vụ** có bị phân tán sai vị trí hay không.

### Bước 4 — Chọn refactoring nhỏ nhất đáp ứng mục tiêu

Mỗi bước nên có lý do gắn với hợp đồng:

| Vấn đề đã xác minh | Phương án có thể cân nhắc | Cần bảo vệ trước/sau |
| --- | --- | --- |
| Nhiều bước độc lập bị gộp trong Long Method | Extract Function | Thứ tự, ngoại lệ, giá trị trả về, side effects |
| Một lớp quản lý nhóm trạng thái độc lập | Extract Class, giữ facade khi cần | Bất biến, quyền truy cập, API công khai |
| Nhiều nơi dùng cùng một công thức nghiệp vụ | Extract Function hoặc tập trung hóa policy | Các trường hợp biên và sự khác biệt hợp lệ giữa consumer |
| Method thuộc về dữ liệu/đối tượng khác | Move Method | Chủ sở hữu bất biến, dependency, phương thức gọi cũ |
| Cùng một thay đổi cần sửa nhiều nơi do quy tắc bị rải | Di chuyển chính sách tới nơi có trách nhiệm rõ | Hợp đồng từng tầng và quá trình chuyển tiếp |

### Bước 5 — Kiểm chứng ở biên và đánh giá kết quả

Chạy lại test hành vi, unit test, integration test và contract test thích hợp; so sánh các đầu vào đại diện trước/sau. Review diff để phát hiện thay đổi điều kiện lọc, thứ tự, lỗi, nullability, transaction hoặc chữ ký công khai.

Chỉ số như số vị trí phải sửa cho một quy tắc, mức trùng lặp, độ phức tạp nhánh, coupling, tần suất lỗi hồi quy hoặc thời gian triển khai một thay đổi có thể giúp đánh giá lợi ích. **Không lấy giảm số dòng, số hàm hoặc tăng coverage đơn thuần làm bằng chứng thiết kế tốt hơn.**

Khi thiếu test hoặc chưa hiểu contract, nhiệm vụ ưu tiên có thể là làm rõ và kiểm thử hợp đồng **trước khi refactor**. Khi phát hiện cần sửa lỗi hoặc thay yêu cầu nghiệp vụ, tách chúng thành thay đổi riêng, kèm test cho hành vi mới.

## 8. Những sai lầm thường gặp

**Chỉ giữ chữ ký mà đổi ngữ nghĩa.** Hàm vẫn nhận và trả cùng kiểu nhưng lọc khác ngưỡng, đổi thứ tự hoặc âm thầm sửa đầu vào. Compiler không bắt được nhiều lỗi hợp đồng loại này.

**Coi tất cả chi tiết bên trong là tùy ý.** Một truy vấn được thay để nhanh hơn có thể làm khác thứ tự kết quả khi thiếu tiêu chí sắp xếp. Một thay đổi thời điểm gửi sự kiện có thể khiến consumer đọc dữ liệu trước khi giao dịch commit.

**Ép gộp Duplicate Code dù hợp đồng khác nhau.** Hai thuật toán cùng công thức hôm nay không đồng nghĩa chúng phải thay đổi cùng nhau. Cần xác nhận chủ sở hữu quy tắc, vòng đời thay đổi và ngoại lệ hợp lệ.

**Bẻ nhỏ Large Class mà làm rơi bất biến.** Nếu trạng thái tồn kho và giữ chỗ phải luôn nhất quán, tách đối tượng và lưu riêng mà thiếu giao dịch/điều phối thích hợp có thể làm mất bảo đảm trước đây.

**Thay lỗi bằng giá trị mặc định “cho an toàn”.** Đổi một thao tác trả lỗi rõ ràng thành `null`, mảng rỗng hoặc `200 OK` có thể khiến caller coi trường hợp thất bại là thành công.

**Nhầm test xanh với chứng minh đầy đủ.** Các test có thể chưa chạm tình huống biên, concurrency, caller ngoài repository hoặc side effects. Test giúp tạo bằng chứng, không thay cho việc hiểu hợp đồng.

## 9. Bài tập tình huống

### Tình huống A — Refactor truy vấn

API trả lịch sử giao dịch theo thời điểm giảm dần; khi thời điểm bằng nhau, hiện tại hệ thống trả theo mã giao dịch tăng dần và ứng dụng di động dựa vào thứ tự đó để phân trang. Nhóm đổi truy vấn sang dùng index mới, bỏ tiêu chí mã giao dịch để tăng tốc.

**Câu hỏi:** Đây có phải refactoring bảo toàn hợp đồng không? Cần kiểm tra gì?

**Gợi ý:** Nếu thứ tự phụ theo mã đã được cam kết hoặc consumer đang dựa vào nó, việc bỏ tiebreak có nguy cơ đổi kết quả phân trang, gây trùng hoặc thiếu bản ghi. Cần kiểm tra contract, consumer, dữ liệu có cùng timestamp, cùng cách phân trang và so sánh đầu ra trước/sau. Hiệu suất chỉ là một mục tiêu; không thể tự bỏ bảo đảm thứ tự.

### Tình huống B — Move Method trong hệ thống tồn kho

Một phương thức tại `OrderService` kiểm tra đủ tồn kho, sau đó trừ số lượng và ghi đơn trong một giao dịch. Vì phương thức truy cập nhiều thuộc tính của `Inventory`, nhóm đề xuất chuyển toàn bộ logic vào `Inventory`.

**Câu hỏi:** Dấu hiệu Feature Envy đã đủ để quyết định chưa?

**Gợi ý:** Chưa. Phải xác định ai sở hữu bất biến tồn kho, ai điều phối giao dịch liên quan đến đơn hàng, các lỗi trả cho caller và quyền truy cập cần thiết. Có thể chuyển phép kiểm tra bất biến vào `Inventory` nhưng để quy trình giao dịch ở lớp điều phối, tùy kiến trúc. Kiểm thử cả thành công, thiếu hàng và lỗi giữa chừng.

### Tình huống C — Chuẩn hóa lỗi

Một dịch vụ trước đây trả lỗi `OUT_OF_STOCK` khi thiếu hàng. Trong lúc Extract Class, nhóm muốn thay bằng `VALIDATION_ERROR` để dùng chung mã lỗi với các trường hợp khác.

**Câu hỏi:** Vì sao đổi này có thể ảnh hưởng bên gọi dù vẫn trả lỗi?

**Gợi ý:** Caller có thể phân nhánh theo mã lỗi để gợi ý người dùng chọn số lượng nhỏ hơn hoặc kích hoạt retry có điều kiện. Đây là thay đổi hợp đồng về lỗi. Nếu muốn chuẩn hóa, phải khảo sát consumer, cập nhật contract và có kế hoạch chuyển đổi riêng.

## 10. Danh sách tự kiểm tra khi review refactoring

Trước khi chấp nhận một thay đổi nhằm xử lý code smell, hãy tự trả lời:

1. **Biên:** Các caller nào có thể nhận thấy thay đổi, kể cả consumer bên ngoài repository?
2. **Tiền điều kiện:** Miền đầu vào hợp lệ có giữ nguyên không? Có tự thắt chặt điều kiện hay thay cách xử lý đầu vào sai không?
3. **Hậu điều kiện:** Kết quả, thứ tự, ngoại lệ, tác dụng phụ và các trường hợp biên có tương đương theo hợp đồng không?
4. **Bất biến:** Logic mới có tiếp tục bảo vệ trạng thái và giao dịch vốn phải nhất quán không?
5. **Bằng chứng:** Test công khai, test tích hợp, dữ liệu đối chiếu và lịch sử thay đổi đã đủ để giảm rủi ro ở phạm vi này chưa?
6. **Lợi ích:** Refactoring giải quyết vấn đề trách nhiệm hoặc khả năng bảo trì nào, có chứng cứ hay chỉ là cảm giác?
7. **Phạm vi:** Nếu cần đổi hành vi nghiệp vụ/API, thay đổi ấy có được tách, mô tả và kiểm thử như một yêu cầu riêng không?

## Ghi nhớ

- **Thiết kế theo hợp đồng** làm rõ tiền điều kiện, hậu điều kiện và bất biến; **kỳ vọng của bên gọi** bao gồm cả những phụ thuộc hành vi đã hình thành trong thực tế và cần được khảo sát.
- **Refactoring đúng nghĩa phải giữ nguyên hành vi quan sát được theo hợp đồng**, kể cả đầu ra, lỗi, thứ tự có ý nghĩa, tác dụng phụ và giao dịch; chỉ giữ nguyên chữ ký không đủ.
- **Code smell là tín hiệu để điều tra.** Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery phải được đánh giá theo trách nhiệm, hợp đồng và cách các consumer thay đổi cùng hệ thống.
- **Test, đặc tả, caller, lịch sử thay đổi và chỉ số** là bằng chứng để lựa chọn phép tái cấu trúc phù hợp; không sửa chỉ vì mã dài, giống nhau hoặc trông phức tạp.
- Khi một thay đổi thực sự đòi hỏi **hợp đồng mới**, hãy xử lý như thay đổi tính năng, sửa lỗi hoặc chuyển đổi tương thích có chủ đích, thay vì giấu nó trong refactoring.
