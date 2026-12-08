# Phát hiện biến, tham số, phương thức và nhánh điều kiện không còn cần

Khi một chức năng được sửa nhiều lần, mã cũ không phải lúc nào cũng biến mất. Một biến được khai báo nhưng không đọc nữa; một tham số vẫn nằm trong chữ ký dù thuật toán không dùng; một phương thức không còn được gọi trực tiếp; một nhánh điều kiện luôn cho cùng kết quả trong miền dữ liệu hiện tại. Những dấu hiệu đó thuộc nhóm **Dead and Redundant Code** (*mã chết và dư thừa*).

Xóa mã không cần thiết có thể giảm độ phức tạp, số đường đi phải kiểm thử và thời gian tìm hiểu chức năng. Nhưng **“tôi không thấy ai gọi” không đồng nghĩa “an toàn để xóa”**. Một phương thức có thể được gọi bằng reflection, tên trong cấu hình hoặc hệ thống bên ngoài. Một biểu thức gán vào biến không dùng có thể vẫn phát sự kiện, tăng bộ đếm hoặc ném lỗi. Một nhánh không xuất hiện trong test có thể chỉ dành cho phiên bản ứng dụng cũ.

Bài này thuộc chương **Mã chết và dư thừa**, trong module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Ta học cách đặt giả thuyết, kiểm tra bằng ngữ cảnh, test và chỉ số, rồi chọn thao tác refactoring phù hợp thay vì xóa máy móc. Cách chẩn đoán cũng hữu ích khi gặp **Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery**.

## 1. Phân biệt mã chết, mã không dùng và mã dư thừa

Các khái niệm thường bị trộn lẫn nhưng không hoàn toàn đồng nghĩa:

| Khái niệm | Ý nghĩa thực hành | Ví dụ | Điều phải xác minh |
| --- | --- | --- | --- |
| **Unreachable code** — mã không thể chạy tới | Không có đường thực thi hợp lệ nào đến một đoạn mã trong phạm vi đã xét | Lệnh sau **return** vô điều kiện | Có cơ chế đặc biệt, ngoại lệ hay code generation ảnh hưởng đến kết luận không? |
| **Unused declaration** — khai báo không được dùng | Biến, import, tham số hoặc hàm không có tham chiếu được phát hiện | Biến cục bộ tạo từ một hằng nhưng không bao giờ được đọc | Phạm vi tìm kiếm đủ rộng chưa; initializer có side effect không? |
| **Dead code** — mã không đóng góp vào hành vi cần thiết | Có thể thực thi hoặc không, nhưng không còn vai trò trong hợp đồng đang hỗ trợ | Một luồng tính kết quả cũ mà không consumer nào còn dùng | Ai sở hữu hợp đồng và còn đường gọi gián tiếp nào không? |
| **Redundant code** — mã dư thừa | Có hoạt động nhưng có thể bỏ/đơn giản hóa mà không đổi hành vi được cam kết | Hai nhánh của một điều kiện thực thi cùng hành vi thuần | So sánh đầy đủ giá trị, lỗi, thứ tự và tác dụng phụ |
| **Legacy compatibility code** — mã tương thích cũ | Có vẻ không cần cho luồng mới nhưng còn phục vụ đối tượng được hỗ trợ | Adapter đọc tên trường sự kiện v1 | Phiên bản cũ, dữ liệu tồn đọng và kế hoạch ngừng hỗ trợ |

**“Không được gọi trong một đợt chạy” chỉ là quan sát; “không thể được gọi trong mọi trường hợp được hỗ trợ” mới là kết luận mạnh hơn.** Cần ghi rõ phạm vi: một hàm không được dùng trong module A chưa chắc không được dùng từ thư viện ngoài; một nhánh không chạy ở staging chưa chắc không chạy ở production.

### Một ví dụ rất dễ nhầm

~~~ts
const ignoredResponse = await sendInvoiceEmail(orderId);
return "DONE";
~~~

Biến **ignoredResponse** không được đọc, nhưng lời gọi **sendInvoiceEmail** có thể gửi email, cập nhật hệ thống, ném lỗi hoặc ảnh hưởng thời gian phản hồi. Xóa cả dòng sẽ thay đổi hành vi. Nếu chỉ muốn bỏ biến không cần thiết mà vẫn giữ tác dụng:

~~~ts
await sendInvoiceEmail(orderId);
return "DONE";
~~~

Đây là khác biệt cơ bản giữa **bỏ một binding không dùng** và **bỏ cả phép tính**. Với phép gọi không có tác dụng phụ quan sát được, việc bỏ toàn bộ biểu thức có thể phù hợp, nhưng phải xác minh chứ không tự suy từ việc kết quả không được sử dụng.

## 2. Biến không còn cần: kiểm tra giá trị và biểu thức tạo giá trị

Một biến cục bộ là ứng viên dọn dẹp khi giá trị của nó không được đọc, không ảnh hưởng kết quả và không tham gia một cơ chế quan sát khác. Nhưng cần xem kỹ **initializer**, phép gán và cách giá trị được tính.

### 2.1. Biến tạo từ giá trị thuần

~~~ts
function formatPrice(priceVnd: number): string {
  const oldPrefix = "VND-"; // Không dùng ở đâu.
  return priceVnd.toLocaleString("vi-VN") + " đ";
}
~~~

Ở đây, **oldPrefix** chỉ nhận một chuỗi literal và không được đọc. Việc bỏ khai báo thường không ảnh hưởng đầu ra. Cần lưu ý **toLocaleString** có kết quả phụ thuộc hỗ trợ locale/runtime, nhưng điều đó không liên quan đến khai báo **oldPrefix**.

### 2.2. Biến có initializer gây tác dụng phụ

~~~ts
function completeOrder(
  orderId: string,
  audit: { record(id: string): void }
): string {
  const unusedAuditResult = audit.record(orderId);
  return "COMPLETED";
}
~~~

Dù biến không dùng và phương thức **record** trả về **void**, lời gọi vẫn có thể ghi audit. Thao tác đơn giản hóa phù hợp hơn là:

~~~ts
function completeOrder(
  orderId: string,
  audit: { record(id: string): void }
): string {
  audit.record(orderId);
  return "COMPLETED";
}
~~~

Đổi này giữ thứ tự ghi audit trước khi trả kết quả. Nếu đội nghiệp vụ muốn loại bỏ audit, đó là **thay đổi hành vi/kiểm soát** riêng, không nên giấu trong refactoring xóa biến.

### 2.3. Các bẫy khi cho rằng một biểu thức “vô hại”

- **Hàm** có thể ghi dữ liệu, gửi event, tăng metric, ném lỗi hoặc làm chậm luồng theo hợp đồng.
- **Property getter** có thể thực hiện logic tùy ý; đọc **object.field** không luôn là thao tác thuần nếu object là Proxy hoặc có getter.
- **Constructor** có thể đăng ký observer hoặc khởi tạo tài nguyên; đối tượng không được dùng về sau không chứng minh việc tạo nó là vô nghĩa.
- **Destructuring** có thể đọc getter, kích hoạt iterator hoặc đặt giá trị mặc định có side effect.
- **Assignment** tới một property có thể kích hoạt setter; bỏ đi có thể đổi trạng thái.
- **Import** module có thể thực thi mã ở cấp module; bỏ import chỉ vì không đọc tên được import có thể tác động đến đăng ký plugin hoặc polyfill.

Do đó, trước khi xóa, hãy tách hai câu hỏi: **giá trị của biến có cần không?** và **việc đánh giá biểu thức tạo giá trị có cần không?**

## 3. Tham số không còn dùng: chữ ký nội bộ khác với API công khai

Một tham số còn trong hàm sau khi logic thay đổi có thể gây hiểu lầm:

~~~ts
function formatStatus(
  status: "NEW" | "PAID",
  legacyLanguage: string
): string {
  return status === "PAID" ? "Đã thanh toán" : "Mới";
}
~~~

Nếu **formatStatus** là hàm private/internal, toàn bộ caller đã được kiểm soát và tham số **legacyLanguage** không còn ảnh hưởng đến kết quả, có thể đổi thành:

~~~ts
function formatStatus(status: "NEW" | "PAID"): string {
  return status === "PAID" ? "Đã thanh toán" : "Mới";
}
~~~

Tuy nhiên, còn hai việc phải xét:

1. **Đối số truyền vào có tác dụng phụ không?** Nếu caller từng gọi **formatStatus(status, readLanguageAndLog())**, việc bỏ đối số sẽ bỏ luôn lời gọi **readLanguageAndLog()**. Cần quyết định có tiếp tục thực hiện tác dụng phụ đó hay không.
2. **Đây có phải chữ ký công khai không?** Đổi số lượng tham số có thể làm consumer khác không biên dịch, làm hỏng reflection/ABI hoặc thay hành vi framework. Có thể giữ phương thức cũ làm adapter/deprecation dù triển khai nội bộ không còn cần tham số.

Ví dụ về một API công khai đang được dùng:

~~~ts
export function createShippingLabel(
  orderId: string,
  legacyLocale?: string
): string {
  return "Shipping label for " + orderId;
}
~~~

Đổi ngay thành hàm chỉ có **orderId** có thể làm hỏng caller TypeScript còn truyền hai đối số, dù bản thân hàm không dùng **legacyLocale**. Nếu cần giữ tương thích, có thể duy trì chữ ký công khai và chỉ ghi rõ tham số cũ đang được giữ cho giai đoạn chuyển tiếp. Việc xóa khỏi API nên có kế hoạch version/deprecation và bằng chứng về consumer.

### Tham số bị bỏ qua có chủ đích

Trong callback, handler hoặc phương thức override, chữ ký đôi khi phải khớp interface do framework cung cấp. Một tham số không dùng **không tự động là mã chết** nếu nó cần để tuân theo contract hoặc biểu đạt vị trí của đối số tiếp theo. Một số dự án dùng tiền tố **_** để thể hiện tham số cố ý không sử dụng; quy ước này phụ thuộc vào ngôn ngữ và cấu hình lint, không phải một giải pháp thiết kế cho mọi trường hợp.

## 4. Phương thức không có caller tĩnh: chưa chắc đã chết

Đối với phương thức private hoặc hàm trong module không export, kết quả phân tích tĩnh không tìm thấy tham chiếu là một tín hiệu mạnh. Tuy nhiên, trong hệ thống có plugin, reflection, dependency injection hoặc dữ liệu cấu hình, tên phương thức có thể được dùng dưới dạng chuỗi:

~~~ts
class ReportJobs {
  generateNightly(): void {
    // Logic tạo báo cáo.
  }
}

const jobs = new ReportJobs();
const configuredMethodName = "generateNightly";
const candidate = Reflect.get(jobs, configuredMethodName);

if (typeof candidate === "function") {
  candidate.call(jobs);
}
~~~

Ở ví dụ này, không có lời gọi trực tiếp kiểu **jobs.generateNightly()**, nhưng phương thức vẫn được thực thi. Nếu tên đến từ database, cấu hình deploy hoặc một plugin bên ngoài, tìm kiếm toàn bộ source hiện tại có thể không thấy nơi tham chiếu.

Các nơi cần điều tra trước khi xóa một phương thức:

| Nguồn phụ thuộc | Ví dụ | Cách xác minh phù hợp |
| --- | --- | --- |
| Tham chiếu tĩnh | Import, lời gọi, subtype override | Find References, call graph, type-check |
| Reflection/đăng ký tự động | Tên class/method đọc bằng chuỗi hoặc annotation | Kiểm tra registry, metadata và test khởi tạo/runtime |
| Plugin hoặc dependency injection | Container tạo service theo tên/token, entrypoint plugin | Kiểm tra cấu hình, module registration và consumer |
| HTTP/CLI/event | Handler ánh xạ vào route, command, tên sự kiện | Test route/command thực tế, schema và consumer |
| Tác vụ định kỳ hoặc dữ liệu lưu | Job name trong scheduler, callback trong database | Kiểm tra lịch chạy, cấu hình và dữ liệu lịch sử |
| Package/library công khai | Consumer ngoài repository gọi API | Tài liệu phát hành, phiên bản được hỗ trợ, contract test |
| Test hoặc build theo điều kiện | Được gọi chỉ trong một variant, test harness hoặc build target | Kiểm tra tất cả target/feature flag được hỗ trợ |

Không phải mọi phương thức từng tồn tại đều phải giữ mãi. Nếu có bằng chứng rằng không còn caller hợp lệ, có thể xóa. Nhưng **phải biết phạm vi cần hỗ trợ**, nhất là khi hệ thống có ứng dụng di động chưa cập nhật, message tồn đọng hoặc nhiều phiên bản chạy song song.

## 5. Nhánh điều kiện không còn cần: chứng minh tính không thể tới

Một nhánh có thể là:

- **Không thể tới về mặt logic** trong mọi lần thực thi của đoạn mã, ví dụ sau **return** vô điều kiện hoặc điều kiện phủ định của một boolean đã kiểm tra.
- **Không thể tới theo tiền điều kiện hiện hành** đã được kiểm chứng, ví dụ trạng thái được chuẩn hóa trước khi vào hàm.
- **Không được đi qua trong số liệu quan sát** vì dữ liệu hiếm, cờ tính năng tắt ở môi trường đang xem hoặc test chưa bao phủ.

Chỉ hai tình huống đầu có thể là ứng viên xóa sau khi bảo vệ phạm vi hợp đồng. Tình huống thứ ba là **thiếu bằng chứng**, không phải kết luận mã chết.

### 5.1. Một nhánh thừa thực sự khi điều kiện là boolean thuần

~~~ts
function statusLabel(status: "NEW" | "PAID"): string {
  const isPaid = status === "PAID";

  if (isPaid) {
    return "Đã thanh toán";
  }
  if (!isPaid) {
    return "Mới";
  }
  return "Không xác định";
}
~~~

**isPaid** luôn là boolean thuần **true** hoặc **false** vì kết quả của phép so sánh nghiêm ngặt. Không có giá trị thứ ba để đi tới dòng cuối, kể cả khi một caller JavaScript truyền trạng thái lạ: phép so sánh vẫn trả boolean. Có thể đơn giản hóa:

~~~ts
function statusLabel(status: "NEW" | "PAID"): string {
  const isPaid = status === "PAID";
  return isPaid ? "Đã thanh toán" : "Mới";
}
~~~

Đây là một trường hợp chứng minh được về mặt logic, không chỉ vì test chưa từng chạy dòng cuối. Nếu phép kiểm tra ban đầu là các lời gọi hàm có tác dụng phụ, không thể tùy ý gộp hoặc đảo thứ tự đánh giá như vậy.

### 5.2. Một nhánh trông thừa nhưng có thể bảo vệ đầu vào runtime

~~~ts
type OrderStatus = "NEW" | "PAID";

function parseStatus(status: OrderStatus): string {
  if (status === "NEW") return "Mới";
  if (status === "PAID") return "Đã thanh toán";
  return "Trạng thái không hỗ trợ";
}
~~~

TypeScript cho biết hai giá trị hợp lệ của **OrderStatus** đã được xử lý. Nhưng **type annotation không phải phép kiểm tra runtime**: một request JSON, một thư viện JavaScript hoặc dữ liệu cũ có thể truyền **"REFUNDED"** vào hàm. Nhánh cuối có thể đang cung cấp fallback cần thiết nếu dữ liệu chưa được kiểm tra ở biên.

Trước khi xóa, hãy xác minh nguồn dữ liệu có được validate runtime hay không, fallback có là hợp đồng công khai hay không, và có consumer/dữ liệu lịch sử nào nằm ngoài union hiện tại hay không. Nếu muốn thay fallback bằng lỗi rõ ràng, đó có thể là **thay đổi hành vi** cần xử lý riêng.

### 5.3. Feature flag và cấu hình triển khai

~~~ts
if (config.enableLegacyExport) {
  exportLegacyReport();
} else {
  exportCurrentReport();
}
~~~

Nếu **enableLegacyExport** luôn **false** ở môi trường developer, không thể kết luận nhánh đầu vô dụng. Có thể một tenant, một bản phát hành khác, một đợt rollback hoặc một job hàng tháng vẫn dùng nó. Cần kiểm tra **ma trận môi trường, phiên bản và khoảng thời gian quan sát**.

Một nhánh ít chạy không nhất thiết là nhánh không cần. Ví dụ phục hồi dữ liệu khi lỗi hiếm, kiểm tra quyền hay xử lý sự kiện từ phiên bản cũ thường chính là nhánh quan trọng nhất cần giữ.

## 6. Ví dụ xuyên suốt: xóa bốn dạng mã dư thừa nhưng giữ API

Giả sử một module đang tạo bản tóm tắt đơn hàng cho giao diện. Qua nhiều lần chỉnh sửa, nó còn một biến literal không dùng, một tham số nội bộ không còn tác dụng, một hàm helper không còn caller và một nhánh logic không thể tới.

### 6.1. Hợp đồng hiện có

Trong ví dụ, phía gọi được cam kết:

1. Hàm công khai **toOrderCard(order)** nhận một đối tượng dữ liệu thông thường (không phải Proxy/getter có tác dụng phụ) với **id: string**, **status: "NEW" | "PAID"**, **totalVnd: number**.
2. Hàm trả một **object mới** gồm đúng **id**, **statusLabel**, **totalVnd**.
3. **NEW** được hiển thị **"Mới"**, **PAID** được hiển thị **"Đã thanh toán"**.
4. Giữ nguyên mã đơn, tổng tiền; không sửa object đầu vào và không có I/O.
5. Chữ ký và các trường trong kết quả công khai phải giữ nguyên.

Các điều kiện trên là **hợp đồng minh họa**. Đặc biệt, trường hợp **status** ngoài miền không phải một yêu cầu tính năng mới; phiên bản sau vẫn cho kết quả từ cùng phép so sánh như phiên bản trước.

### 6.2. Trước refactoring

~~~ts
export type Order = Readonly<{
  id: string;
  status: "NEW" | "PAID";
  totalVnd: number;
}>;

export type OrderCard = Readonly<{
  id: string;
  statusLabel: string;
  totalVnd: number;
}>;

function formatStatus(
  status: Order["status"],
  legacyLanguage: string
): string {
  const isPaid = status === "PAID";
  if (isPaid) return "Đã thanh toán";
  if (!isPaid) return "Mới";
  return "Không xác định";
}

function makeLegacyMarker(orderId: string): string {
  return "legacy:" + orderId;
}

export function toOrderCard(order: Order): OrderCard {
  const unusedDisplayVersion = "v1";

  return {
    id: order.id,
    statusLabel: formatStatus(order.status, "vi"),
    totalVnd: order.totalVnd,
  };
}
~~~

Phân tích theo bốn nhóm:

| Vị trí | Dấu hiệu | Bằng chứng cần xác minh |
| --- | --- | --- |
| **unusedDisplayVersion** | Biến chỉ nhận string literal, không được đọc | Không tham gia macro, code generation hay hành vi ngoài lề; initializer thuần |
| **legacyLanguage** | Tham số nội bộ không xuất hiện trong thân hàm | Hàm không export/không tra cứu động; caller chỉ truyền literal **"vi"** |
| **makeLegacyMarker** | Helper không được gọi trong module | Không export và không được registry/reflection dùng; không có tác dụng khi chỉ khai báo |
| **return "Không xác định"** | Nhánh cuối không thể tới vì **isPaid** luôn boolean | Đường điều khiển trước đó luôn trả ở một trong hai nhánh |

Đây là những **giả định phải được xác minh ở mã thực tế**. Trong ví dụ tự chứa này, các phần nội bộ không có caller động và không có tác dụng phụ. Chúng có thể được loại bỏ mà không đổi hợp đồng công khai.

### 6.3. Sau refactoring

~~~ts
export type Order = Readonly<{
  id: string;
  status: "NEW" | "PAID";
  totalVnd: number;
}>;

export type OrderCard = Readonly<{
  id: string;
  statusLabel: string;
  totalVnd: number;
}>;

function formatStatus(status: Order["status"]): string {
  return status === "PAID" ? "Đã thanh toán" : "Mới";
}

export function toOrderCard(order: Order): OrderCard {
  return {
    id: order.id,
    statusLabel: formatStatus(order.status),
    totalVnd: order.totalVnd,
  };
}
~~~

Đã bỏ **một biến**, **một tham số nội bộ**, **một helper không dùng** và **một nhánh thừa**. Quan trọng hơn, ta **không** đổi tên hàm public, chữ ký, thứ tự trường, tên khóa hay quy tắc hiển thị. Kết quả cho **NEW** và **PAID** giữ nguyên; biểu thức so sánh **status === "PAID"** được đánh giá một lần ở cả hai phiên bản.

Nếu chỉ xóa biến mà giữ nguyên mọi thứ khác, ít mã được loại bỏ hơn nhưng vẫn có thể là một bước refactoring hợp lý. Không cần gom nhiều thay đổi không liên quan trong một PR chỉ để tăng số dòng bị xóa.

### 6.4. Test hợp đồng ở biên công khai

Có thể dùng Vitest để ghi nhận hành vi trước khi sửa rồi chạy lại trên phiên bản sau:

~~~ts
import { describe, expect, it } from "vitest";
import { toOrderCard } from "./order-card";

describe("toOrderCard public contract", () => {
  it.each([
    ["NEW", "Mới"],
    ["PAID", "Đã thanh toán"],
  ] as const)("hiển thị %s", (status, expectedLabel) => {
    const order = Object.freeze({
      id: "ORD-42",
      status,
      totalVnd: 250_000,
    });

    const result = toOrderCard(order);
    expect(result).toStrictEqual({
      id: "ORD-42",
      statusLabel: expectedLabel,
      totalVnd: 250_000,
    });
    expect(result).not.toBe(order);
    expect(order.totalVnd).toBe(250_000);
  });

  it("giữ nguyên giá trị tổng tiền bằng 0", () => {
    expect(toOrderCard({
      id: "ORD-0",
      status: "NEW",
      totalVnd: 0,
    })).toStrictEqual({
      id: "ORD-0",
      statusLabel: "Mới",
      totalVnd: 0,
    });
  });
});
~~~

Các test này cung cấp bằng chứng cho hợp đồng minh họa, không phải chứng minh tuyệt đối tương đương ở mọi bối cảnh. Khi làm với code thật, hãy bổ sung kiểm tra caller ngoài module, serialization, trạng thái mutable, exception và side effect nếu chúng có trong hợp đồng.

**Lưu ý về thực thi:** các khối TypeScript/Vitest là ví dụ học thuật, không phải báo cáo rằng đã chạy test hay đã kiểm tra build của một dự án thực tế.

## 7. Quy trình chẩn đoán mã chết và dư thừa

Một trình tự an toàn nên đi từ **dấu hiệu** đến **bằng chứng** trước khi xóa:

~~~text
Phát hiện ứng viên (biến / tham số / method / nhánh)
                         |
                         v
      Xác định phạm vi và hợp đồng được hỗ trợ
                         |
                         v
      Phân tích tham chiếu tĩnh + đường gọi động
                         |
                         v
      Kiểm tra side effect, lỗi và luồng trạng thái
                         |
                         v
          Test baseline + dữ liệu vận hành
                         |
                +--------+--------+
                |                 |
       Chưa đủ bằng chứng    Đủ bằng chứng
                |                 |
       Điều tra/quan sát          v
                            Xóa bước nhỏ
                                 |
                                 v
                       Test + review + theo dõi
~~~

### Bước 1 — Phân loại ứng viên và đặt giả thuyết

Viết rõ **điều gì đang bị nghi là thừa** và **vì sao**. Ví dụ: “Tham số **legacyLanguage** không còn được dùng bởi hàm private **formatStatus**; sau khi xác minh các caller không cần đánh giá biểu thức đối số, có thể bỏ nó và không đổi đầu ra”.

Đồng thời nêu giả thuyết thay thế: “Có caller động hoặc lời gọi tạo side effect, nên việc bỏ tham số có thể thay đổi hành vi”. Hai giả thuyết giúp người đọc không chỉ tìm bằng chứng ủng hộ ý định xóa.

### Bước 2 — Xác định biên và đường gọi

Với biến local, phạm vi thường hẹp. Với phương thức public, class xuất từ package, handler hoặc nhánh tính năng, phạm vi có thể vượt repository. Liệt kê caller, phiên bản đang hỗ trợ, dữ liệu lịch sử, cấu hình và cách mã được khởi tạo.

### Bước 3 — Dùng công cụ tĩnh để tạo danh sách ứng viên

Trong dự án TypeScript, những công cụ sau có thể hỗ trợ khi được cấu hình đúng:

- **TypeScript compiler:** các tùy chọn **noUnusedLocals** và **noUnusedParameters** giúp phát hiện một số khai báo/tham số không dùng; phân tích luồng có thể cảnh báo điều kiện hoặc nhánh bất khả thi ở các tình huống xác định.
- **ESLint/linters:** quy tắc về biến, import hoặc biểu thức không sử dụng có thể cung cấp tín hiệu bổ sung. Quy tắc, ngoại lệ và cơ chế code generation khác nhau giữa dự án.
- **IDE Find References/Call Hierarchy:** tìm tham chiếu tĩnh và điểm gọi, hỗ trợ phân tích tính công khai của phương thức.
- **Tìm kiếm văn bản:** tìm tên phương thức, chuỗi cấu hình, route, event và id của job mà trình phân tích tĩnh có thể không theo dõi.
- **Báo cáo build/tree-shaking:** giúp hiểu mã có được đưa vào bundle cụ thể không, nhưng mã vắng trong một bundle không chứng minh nó không cần ở target khác.

Ví dụ một vài lệnh tìm kiếm minh họa, **không phải kết quả chạy từ repository thực tế**:

~~~bash
rg -n "legacyLanguage|makeLegacyMarker" src
rg -n "Reflect|getMethod|registry|handlerName" src
rg -n "enableLegacyExport|legacyExport" src
~~~

Tìm không thấy kết quả không đảm bảo không có consumer ngoài repository hoặc dữ liệu cấu hình được tạo lúc chạy. Cần kết hợp phân tích tĩnh với kiến thức kiến trúc và bằng chứng runtime.

### Bước 4 — Kiểm tra đường đi và tác dụng phụ

Với một dòng “không dùng”, tách **giá trị trả về** và **hành vi khi tính toán**. Với một nhánh “không chạy”, xem nó bị chặn bằng logic chắc chắn hay chỉ không được test. Với một hàm không gọi tĩnh, tìm registry, HTTP route, DI, reflection và lịch job.

Những câu hỏi quan trọng:

1. Bỏ code có làm thay đổi đầu ra hoặc lỗi được trả cho caller không?
2. Có làm thay đổi số lần/thứ tự ghi dữ liệu, phát event, audit hoặc kiểm tra quyền không?
3. Có làm thay đổi vòng đời của đối tượng, transaction hoặc lock không?
4. Có tác động đến API của những consumer đang được hỗ trợ không?
5. Nhánh cũ còn cần cho data migration, rollback hoặc sự kiện từ phiên bản trước không?

### Bước 5 — Ghi baseline, xóa từng phần nhỏ

Đặt test tại hợp đồng công khai và đường lỗi quan trọng trước khi sửa. Khi phù hợp, so sánh kết quả trước/sau trên tập dữ liệu đại diện; thêm test trường hợp biên và phiên bản cũ. Xóa một nhóm nhỏ, xem diff và kiểm chứng rồi mới đi tiếp.

Nếu phát hiện bug hoặc yêu cầu thay đổi policy, **tách bug fix/feature change khỏi refactoring**. Không sửa quy tắc nghiệp vụ chỉ vì dọn mã chết đã giúp nhìn thấy một điều bất hợp lý.

### Bước 6 — Theo dõi sau triển khai

Đối với phương thức hoặc feature flag có consumer runtime, có thể cần rollout theo giai đoạn, telemetry thích hợp, thông báo deprecation và kế hoạch rollback. Chỉ bỏ đường tương thích khi có bằng chứng phạm vi hỗ trợ đã thay đổi. Việc có một nhánh chưa xuất hiện trong log thời gian ngắn không tự đủ để kết luận đã hết người dùng.

## 8. Không đồng nhất “không có coverage” với “không dùng”

Coverage cho biết mã nào được chạy **trong tập test hoặc đợt đo cụ thể**. Một nhánh chỉ chạy khi hạn mức vượt ngưỡng, khi xử lý refund, khi job cuối tháng thực thi hoặc khi một dependency lỗi có thể không xuất hiện trong test thông thường.

| Bằng chứng | Có thể kết luận gì? | Không thể tự kết luận gì? |
| --- | --- | --- |
| Compiler cảnh báo biến local không dùng | Không có tham chiếu được nhận diện trong phạm vi phân tích | Initializer có thể an toàn để bỏ toàn bộ |
| IDE báo method có 0 caller | Không thấy lời gọi tĩnh trong phạm vi index | Không tồn tại reflection, plugin hoặc caller ngoài repository |
| Coverage 0% ở một nhánh | Nhánh chưa chạy trong bộ đo này | Nhánh không thể chạy hoặc không còn yêu cầu |
| Feature flag luôn false ở staging | Môi trường staging hiện không đi qua nhánh | Production, tenant hoặc phiên bản khác không dùng |
| Log cho thấy không gọi API cũ trong một thời gian | Chưa quan sát thấy lời gọi trong phạm vi instrument và khoảng thời gian đó | Không có client offline, job hiếm hoặc dữ liệu cũ |
| Contract test vẫn xanh sau xóa | Những hành vi được test vẫn đạt | Mọi hành vi và mọi consumer đều tương thích |

**Bằng chứng tốt nhất thường là sự kết hợp**: phân tích code, tài liệu hợp đồng, owner xác nhận, test, quan sát runtime và dữ liệu triển khai. Sự tin cậy phải tương xứng với mức độ nguy hiểm khi xóa.

## 9. Đo lợi ích và rủi ro sau khi loại bỏ mã thừa

Xóa nhiều dòng không tự chứng minh thiết kế tốt hơn. Hãy xem:

| Chỉ số/quan sát | Giá trị sử dụng | Lưu ý |
| --- | --- | --- |
| Số nhánh và đường đi cần hiểu | Độ phức tạp nhận thức có giảm không? | Không đánh đổi bằng cách xóa xử lý lỗi cần thiết |
| Số khai báo/method không còn dùng | Mã tồn đọng có giảm không? | Chỉ đếm ứng viên đã xác minh, không tính API tương thích |
| Số caller hoặc điểm cấu hình chịu ảnh hưởng | Rủi ro thay đổi lan rộng ra sao? | Caller động có thể không xuất hiện trong phân tích tĩnh |
| Thời gian sửa một yêu cầu tương đương | Có dễ hiểu và ít rủi ro hơn không? | Bị ảnh hưởng bởi độ khó yêu cầu và năng lực nhóm |
| Lỗi hồi quy sau thay đổi | Có phá hợp đồng ngoài ý muốn không? | Không có lỗi được báo ngay chưa chứng minh an toàn tuyệt đối |
| Tần suất nhánh cũ được gọi | Có còn đường tương thích đang hoạt động? | Cần thời gian quan sát đủ cho job hiếm và người dùng offline |

Mục tiêu là **giảm mã không còn cần thiết trong phạm vi hợp đồng được bảo vệ**, không đạt một con số “dead code bằng 0” bằng cách xóa các phần xử lý hiếm nhưng quan trọng.

## 10. Quan hệ với những code smell khác

| Code smell | Mã chết/dư thừa có thể liên quan thế nào? | Không nên làm gì máy móc? |
| --- | --- | --- |
| **Long Method** | Các biến tạm, nhánh cũ và bước xử lý không còn cần khiến hàm khó đọc | Xóa mọi nhánh ít được test hoặc làm đổi thứ tự side effect |
| **Large Class** | Lớp chứa method cũ, field không dùng và nhiều adapter | Xóa phương thức public/extension point chỉ vì IDE báo ít caller |
| **Duplicate Code** | Một bản sao quy tắc có thể không còn dùng, hoặc hai nhánh lặp cùng kết quả | Hợp nhất/xóa trước khi xác nhận nguồn đặc tả và caller |
| **Feature Envy** | Phương thức đọc nhiều dữ liệu nơi khác, một số tham số trở nên thừa sau khi Move Method | Bỏ các tham số/method mà framework vẫn yêu cầu |
| **Shotgun Surgery** | Những đoạn kiểm tra cũ bị sao chép ở nhiều module nên mỗi thay đổi phải sửa nhiều nơi | Xóa hàng loạt mà không kiểm tra hợp đồng riêng từng biên |

Ví dụ, sau Extract Class, một phương thức cũ trong lớp gốc có thể chỉ làm ủy quyền:

~~~ts
interface BillingService {
  calculateTotalVnd(orderId: string): number;
}

class LegacyBillingFacade {
  constructor(private readonly billing: BillingService) {}

  calculateTotalVnd(orderId: string): number {
    return this.billing.calculateTotalVnd(orderId);
  }
}
~~~

Nếu **LegacyBillingFacade** là API đang hỗ trợ, phương thức chỉ chuyển tiếp không phải mã chết chỉ vì không chứa logic nghiệp vụ. Nó có vai trò **giữ tương thích**. Khi nào bỏ nó là quyết định về vòng đời API, không chỉ là quyết định về độ dài mã.

## 11. Các sai lầm thường gặp

**Xóa cả lệnh khi chỉ biến nhận kết quả không dùng.** Lệnh có thể gửi mail, log, audit, ghi database hoặc ném lỗi. Hãy xem side effect trước.

**Dựa hoàn toàn vào tìm kiếm văn bản hoặc Find References.** Reflection, plugin, method name trong cấu hình, event router và package consumer có thể vượt phạm vi phân tích tĩnh.

**Xóa phương thức public để hết cảnh báo lint.** Có thể phá lời gọi ở thư viện đã phát hành hoặc hợp đồng của framework. Cần cân nhắc giữ adapter hoặc deprecation.

**Xem một nhánh không có coverage là nhánh chết.** Những điều kiện rất hiếm có thể là xử lý lỗi hoặc đường khôi phục cần thiết.

**Tin type annotation thay cho validation runtime.** JSON, JavaScript và dữ liệu cũ có thể đưa vào giá trị ngoài union; nhánh fallback đôi khi vẫn cần.

**Thay cả refactoring lẫn chính sách nghiệp vụ trong một PR.** Điều này làm khó xác định khác biệt nào là chủ đích nếu test thất bại.

**Giữ mọi thứ vì sợ xóa.** Không xóa mã chết đã xác minh cũng có chi phí: làm tăng độ phức tạp, thời gian tìm hiểu và khả năng người mới sửa nhầm đường cũ. Cần cơ chế quyết định dựa trên bằng chứng, không giữ mã vô thời hạn chỉ vì tên **legacy**.

## 12. Bài tập tình huống

### Tình huống A — Biến không dùng nhưng thao tác có tác dụng

~~~ts
const ignored = paymentGateway.capture(paymentId);
return { success: true };
~~~

**Câu hỏi:** Cảnh báo biến **ignored** không dùng có nghĩa có thể xóa dòng không? Cần kiểm tra điều gì?

**Gợi ý:** Không. **capture** có thể là thao tác thanh toán có tác dụng và có thể ném lỗi. Nếu kết quả không cần, có thể chỉ bỏ binding mà giữ lời gọi, nhưng phải kiểm tra semantics của async/Promise: có cần **await** để giữ thứ tự và truyền lỗi như hợp đồng hiện hành không? Không được tự thêm hoặc bỏ **await** như refactoring vô hại nếu hành vi sẽ khác.

### Tình huống B — Tham số public đã bị bỏ khỏi logic

Thư viện có **generateLabel(orderId, locale)** nhưng hai năm qua chỉ hỗ trợ một ngôn ngữ. IDE báo **locale** không dùng; nhiều client vẫn cài phiên bản thư viện cũ.

**Câu hỏi:** Xóa tham số ngay có thể gây vấn đề gì? Khi nào được phép bỏ?

**Gợi ý:** Consumer có thể còn gọi với hai đối số; đổi chữ ký có thể ảnh hưởng type/source compatibility, ABI hoặc reflection tùy môi trường. Nên xem contract và hỗ trợ adapter/deprecation. Chỉ bỏ khi chính sách version và phạm vi consumer cho phép.

### Tình huống C — Phương thức “không ai gọi”

Một worker có phương thức **runMonthlySettlement** không xuất hiện trong call graph; cấu hình job lưu tên phương thức này dưới dạng chuỗi và chỉ chạy ngày cuối tháng.

**Câu hỏi:** Cần thêm bằng chứng nào trước khi xóa?

**Gợi ý:** Kiểm tra scheduler, cấu hình thực tế, lịch chạy theo tháng, dữ liệu backlog, reflection/runtime registration và owner nghiệp vụ. Coverage từ test ngày thường không có giá trị phủ định việc job còn dùng.

### Tình huống D — Nhánh trạng thái ngoài union

Code TypeScript xử lý **status: "NEW" | "PAID"** và có nhánh fallback **"UNKNOWN"**. Một đội đề xuất bỏ fallback vì compiler thấy mọi trạng thái đã được xử lý.

**Câu hỏi:** Việc xóa có luôn an toàn không?

**Gợi ý:** Không. TypeScript không kiểm tra dữ liệu JSON ở runtime; có thể có dữ liệu v1 hoặc caller JavaScript đưa trạng thái khác vào. Nếu đã validate dữ liệu ở biên, fallback có thể là ứng viên; nếu nó đang là hợp đồng với dữ liệu không hợp lệ, việc bỏ có thể thay đổi hành vi.

### Tình huống E — Cờ tính năng tắt lâu ngày

Nhánh **if (enableLegacyExport)** không chạy trong các test và staging. Một phiên bản cũ của hệ thống đối tác vẫn có khả năng yêu cầu định dạng legacy khi rollback.

**Câu hỏi:** Có đủ cơ sở xóa nhánh không? Đề xuất quy trình nào?

**Gợi ý:** Chưa. Cần xác minh cam kết hỗ trợ rollback, client/đối tác còn dùng, khoảng thời gian quan sát đủ dài và dữ liệu tồn đọng. Sau khi chốt thời điểm ngừng hỗ trợ, bổ sung test, deprecation và triển khai theo giai đoạn; khi rút bỏ nhánh, cập nhật tài liệu và giám sát lỗi.

## 13. Checklist trước khi xóa một phần mã

1. **Loại dấu hiệu:** Đây là biến/tham số/method không dùng, nhánh không thể tới hay logic chỉ thừa trong một vài kịch bản?
2. **Bằng chứng:** Tôi có chứng minh được sự không cần thiết, hay chỉ quan sát rằng test/IDE không tìm thấy sử dụng?
3. **Hợp đồng:** Có caller ngoài repository, public API, reflection, config, plugin, scheduler hoặc dữ liệu lịch sử không?
4. **Tác dụng phụ:** Việc tạo giá trị có I/O, audit, exception, getter, constructor, setter, lock hoặc thay đổi trạng thái không?
5. **Điều kiện biên:** Nhánh bị xóa có cần cho lỗi hiếm, giá trị ngoài miền, phiên bản cũ hoặc feature flag theo môi trường không?
6. **Đầu vào/đầu ra:** Giá trị, thứ tự, kiểu, định dạng, mã lỗi và tác dụng phụ có giữ nguyên theo hợp đồng không?
7. **Kiểm thử:** Đã có baseline, test caller, integration/contract test và kiểm tra đường lỗi phù hợp chưa?
8. **Tương thích:** Nếu cần bỏ API/luồng cũ, có kế hoạch deprecation, migration, quan sát và rollback không?
9. **Mục tiêu:** Việc xóa có thực sự giảm rủi ro bảo trì, hay chỉ nhằm tăng số dòng bị xóa?
10. **Phân loại thay đổi:** Nếu phải đổi hợp đồng hoặc sửa bug, đã tách phần đó khỏi refactoring thuần túy chưa?

## Ghi nhớ

- **Mã không có tham chiếu tĩnh, không có coverage hoặc ít được gọi chưa chắc là mã chết.** Phạm vi runtime, reflection, cấu hình, consumer ngoài repository và feature flag đều quan trọng.
- **Xem cả biểu thức lẫn binding.** Xóa biến không dùng có thể an toàn; xóa initializer có side effect hoặc exception có thể phá hợp đồng.
- **Tham số/phương thức public có thể phải giữ để tương thích**, dù triển khai nội bộ không còn cần đến chúng.
- **Chỉ xóa nhánh khi có bằng chứng về miền đầu vào và luồng điều khiển**, không suy từ type annotation hay dữ liệu test thiếu bao phủ.
- **Chọn refactoring theo bằng chứng** từ code, test, đặc tả, lịch sử thay đổi và vận hành. Mục tiêu là giảm trách nhiệm và phức tạp không cần thiết trong khi bảo toàn hành vi, không phải xóa càng nhiều dòng càng tốt.
