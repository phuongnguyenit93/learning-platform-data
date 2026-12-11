# Phân biệt quan hệ thay thế kiểu với nhu cầu tái sử dụng mã

Kế thừa thường được dùng để chia sẻ mã: một lớp con nhận lại phương thức và trường từ lớp cha, sau đó bổ sung hoặc ghi đè hành vi. Cách làm này có thể giảm mã lặp, nhưng cũng tạo ra một quan hệ mạnh: nơi sử dụng lớp cha có thể nhận lớp con thay thế. Nếu lớp con chỉ được tạo ra để tái sử dụng vài phương thức mà không giữ đúng cam kết của lớp cha, quan hệ kế thừa có thể làm chương trình sai khi thay thế implementation.

Trong thiết kế hướng đối tượng, **kế thừa kiểu (subtyping)** và **tái sử dụng mã (code reuse)** là hai nhu cầu khác nhau. Kế thừa kiểu nói rằng một giá trị của kiểu con có thể được dùng ở nơi yêu cầu kiểu cha mà không phá vỡ tính đúng đắn mà bên sử dụng mong đợi. Tái sử dụng mã chỉ nói rằng một phần logic đã viết có thể được dùng lại ở nhiều nơi. Có thể tái sử dụng bằng hàm, composition, delegation, strategy hoặc module dùng chung mà không cần thiết lập quan hệ subtype.

Để giữ liên kết lỏng, hãy chọn kế thừa khi quan hệ thay thế có ý nghĩa và hợp đồng hành vi tương thích. Khi mục tiêu chính chỉ là dùng lại một thuật toán hoặc vài thao tác, composition hay hàm dùng chung thường giúp giới hạn coupling tốt hơn.

## 1. Hai câu hỏi thiết kế khác nhau

Trước khi dùng từ khóa extends, hãy tách hai câu hỏi:

1. **Quan hệ kiểu:** Một đối tượng của lớp con có thực sự là một trường hợp có thể thay thế cho lớp cha trong mọi ngữ cảnh hợp lệ mà consumer dựa vào không?
2. **Tái sử dụng:** Có phần logic nào muốn dùng chung mà không cần tạo quan hệ thay thế giữa các kiểu không?

Ví dụ, ExpressDelivery có thể là một loại DeliveryOption nếu nó tuân theo hợp đồng mà mọi phương thức nhận DeliveryOption yêu cầu. Nhưng AuditLogger và FileLogger không nhất thiết cần kế thừa một lớp FileHandler chỉ vì cả hai muốn dùng chung logic định dạng dòng log. Chúng có thể dùng một formatter riêng.

| Tiêu chí | Kế thừa kiểu | Tái sử dụng mã |
|---|---|---|
| Mục đích | Biểu diễn quan hệ subtype có thể thay thế | Chia sẻ logic hoặc hành vi đã có |
| Câu hỏi chính | Lớp con có giữ đúng hợp đồng lớp cha không? | Có thể dùng lại phần logic nào? |
| Quan hệ tạo ra | Quan hệ kiểu và thường cả phụ thuộc triển khai | Có thể không tạo quan hệ kiểu |
| Rủi ro | Vi phạm LSP, kế thừa trạng thái hoặc hành vi không phù hợp | Lặp logic hoặc tạo helper quá chung nếu thiết kế kém |
| Lựa chọn thường gặp | Kế thừa khi có subtype thực sự | Hàm, composition, delegation, strategy, module dùng chung |

Kế thừa vừa có thể tạo quan hệ kiểu vừa chia sẻ implementation. Nhưng khả năng chia sẻ implementation không chứng minh quan hệ kiểu là đúng. Đây là điểm cần giữ rõ khi đánh giá một thiết kế.

## 2. Quan hệ thay thế và nguyên tắc Liskov

**Liskov Substitution Principle (LSP)** yêu cầu đối tượng của kiểu con có thể thay thế đối tượng của kiểu cha mà không làm hỏng tính đúng đắn của chương trình. Consumer chỉ dựa vào hợp đồng của kiểu cha; nó không nên phải kiểm tra lớp cụ thể hoặc biết một ngoại lệ ngầm của lớp con để sử dụng an toàn.

Một cách diễn đạt thực tế:

- Kiểu con không đòi hỏi điều kiện đầu vào nghiêm ngặt hơn hợp đồng kiểu cha.
- Kiểu con không làm yếu kết quả hoặc cam kết mà kiểu cha bảo đảm.
- Kiểu con giữ các bất biến mà consumer có quyền dựa vào.
- Kiểu con không tạo tác dụng phụ hoặc giới hạn bất ngờ trái với hợp đồng.
- Hành vi quan sát được vẫn phù hợp khi thay một implementation bằng implementation khác.

LSP không yêu cầu lớp con có cùng mã nguồn hoặc cùng thuật toán với lớp cha. Hai implementation có thể khác nhau hoàn toàn bên trong nhưng vẫn thay thế được nếu chúng giữ cùng hợp đồng hành vi.

Ví dụ, một consumer làm việc với PaymentMethod có thể yêu cầu authorize(amount) và dựa vào kết quả được định nghĩa rõ. CardPayment và WalletPayment có thể là các implementation thay thế nếu chúng tuân theo cùng cam kết về số tiền, trạng thái, lỗi và cách xử lý giao dịch. Nếu một lớp con âm thầm bỏ qua bước xác thực hoặc diễn giải thành công khác đi, quan hệ thay thế đã bị phá vỡ.

## 3. Ví dụ: lớp con làm yếu hợp đồng của lớp cha

Giả sử lớp cha mô tả một kho lưu trữ cho phép lưu và tìm bản ghi:

~~~ts
type RecordItem = Readonly<{
  id: string;
  value: string;
}>;

class RecordStore {
  async save(item: RecordItem): Promise<void> {
    // Lưu bản ghi và hoàn tất sau khi đã xác nhận.
  }

  async findById(id: string): Promise<RecordItem | null> {
    // Trả về bản ghi đã lưu hoặc null.
    return null;
  }
}
~~~

Một lớp con được tạo để tái sử dụng vài phương thức nhưng lại chỉ lưu trong bộ nhớ và xóa dữ liệu sau mỗi lần khởi động. Điều đó không nhất thiết sai nếu hợp đồng chỉ yêu cầu lưu tạm. Nhưng nếu consumer dựa vào cam kết rằng save hoàn tất khi bản ghi được lưu bền vững, implementation này không thể thay thế RecordStore.

Một trường hợp khác là lớp con ghi đè save để từ chối một số giá trị hợp lệ theo hợp đồng cha. Consumer có thể truyền một RecordItem mà RecordStore chấp nhận, nhưng lớp con ném lỗi vì áp đặt thêm điều kiện. Lớp con đã làm hẹp miền đầu vào được hỗ trợ.

Trong LSP, lớp con không nên tăng tiền điều kiện hoặc giảm hậu điều kiện. Nếu lớp cha cho phép lưu mọi RecordItem hợp lệ, lớp con không thể tự ý yêu cầu thêm một trường đặc biệt mà không thay đổi hợp đồng chung.

## 4. Ví dụ kinh điển: hình chữ nhật và hình vuông

Một hình vuông là một hình chữ nhật trong hình học, nhưng việc mô hình hóa Square kế thừa Rectangle trong một API mutable có thể vi phạm hợp đồng.

~~~ts
class Rectangle {
  constructor(
    protected width: number,
    protected height: number
  ) {}

  setWidth(width: number): void {
    this.width = width;
  }

  setHeight(height: number): void {
    this.height = height;
  }

  area(): number {
    return this.width * this.height;
  }
}

class Square extends Rectangle {
  setWidth(width: number): void {
    this.width = width;
    this.height = width;
  }

  setHeight(height: number): void {
    this.width = height;
    this.height = height;
  }
}
~~~

Consumer của Rectangle có thể giả định rằng thay đổi chiều rộng không làm thay đổi chiều cao:

~~~ts
function resizeRectangle(rectangle: Rectangle): void {
  rectangle.setWidth(10);
  rectangle.setHeight(5);

  if (rectangle.area() !== 50) {
    throw new Error("Unexpected rectangle area");
  }
}
~~~

Với Rectangle, kết quả là 50. Với Square, lời gọi setHeight(5) cũng thay đổi chiều rộng thành 5, nên diện tích là 25. Square có quan hệ hình học với Rectangle, nhưng không thay thế được Rectangle trong hợp đồng mutable này.

Vấn đề không nằm ở toán học. API của Rectangle cho phép thay đổi độc lập width và height; Square cần duy trì bất biến hai cạnh bằng nhau. Hai hợp đồng hành vi xung đột.

Có thể mô hình hóa các hình bằng một abstraction chỉ đọc nếu consumer chỉ cần tính diện tích:

~~~ts
interface Shape {
  area(): number;
}

class RectangleShape implements Shape {
  constructor(
    private readonly width: number,
    private readonly height: number
  ) {}

  area(): number {
    return this.width * this.height;
  }
}

class SquareShape implements Shape {
  constructor(private readonly side: number) {}

  area(): number {
    return this.side * this.side;
  }
}
~~~

Ở đây RectangleShape và SquareShape cùng đáp ứng hợp đồng Shape. Consumer chỉ dựa vào năng lực tính diện tích, không giả định khả năng thay đổi kích thước theo một cách cụ thể.

Bài học là hãy thiết kế abstraction quanh hành vi consumer cần. Một quan hệ trong thế giới thực hoặc trong phân loại khái niệm không tự động trở thành quan hệ kế thừa phù hợp trong API phần mềm.

## 5. Tái sử dụng mã bằng kế thừa có thể tạo phụ thuộc không mong muốn

Giả sử nhiều loại báo cáo cần định dạng tiêu đề và ngày. Một nhóm có thể tạo lớp cha BaseReport chứa cả formatter, kết nối database và quy trình xuất:

~~~ts
class BaseReport {
  protected formatDate(date: Date): string {
    return date.toISOString().slice(0, 10);
  }

  protected loadData(): Promise<unknown[]> {
    // Đọc dữ liệu từ nguồn mặc định.
    return Promise.resolve([]);
  }

  async export(): Promise<void> {
    const data = await this.loadData();
    // Định dạng và xuất.
  }
}
~~~

Sau đó SalesReport và AuditReport kế thừa BaseReport chỉ để dùng formatDate. Nhưng chúng vô tình nhận cả hợp đồng loadData, export và các chi tiết triển khai khác. Khi BaseReport thay đổi vì một loại báo cáo, lớp còn lại có thể bị ảnh hưởng.

Đây là một dạng **fragile base class**: thay đổi ở lớp cha có thể làm lớp con hỏng vì chúng phụ thuộc vào phương thức, trạng thái hoặc thứ tự gọi nội bộ mà không phải trách nhiệm của chúng.

Nếu mục tiêu chỉ là dùng chung cách định dạng ngày, có thể tách hàm:

~~~ts
function formatReportDate(date: Date): string {
  return date.toISOString().slice(0, 10);
}

class SalesReport {
  title(date: Date): string {
    return formatReportDate(date);
  }
}

class AuditReport {
  title(date: Date): string {
    return formatReportDate(date);
  }
}
~~~

Hai lớp dùng lại logic nhưng không bị ràng buộc vào vòng đời hoặc hợp đồng của nhau. Hàm formatter có thể được kiểm thử độc lập và thay đổi mà không ảnh hưởng quan hệ kiểu của hai lớp.

## 6. Dùng composition và delegation để tái sử dụng

**Composition** tạo một đối tượng từ các thành phần cộng tác. **Delegation** cho phép đối tượng chuyển một phần công việc cho collaborator thay vì kế thừa implementation từ lớp cha.

Ví dụ, hai loại báo cáo cần cùng một formatter:

~~~ts
interface DateFormatter {
  format(date: Date): string;
}

class IsoDateFormatter implements DateFormatter {
  format(date: Date): string {
    return date.toISOString().slice(0, 10);
  }
}

class LocalDateFormatter implements DateFormatter {
  format(date: Date): string {
    return new Intl.DateTimeFormat("vi-VN").format(date);
  }
}

class SalesReport {
  constructor(private readonly dates: DateFormatter) {}

  title(createdAt: Date): string {
    return this.dates.format(createdAt);
  }
}

class AuditReport {
  constructor(private readonly dates: DateFormatter) {}

  title(recordedAt: Date): string {
    return this.dates.format(recordedAt);
  }
}
~~~

SalesReport và AuditReport đều sử dụng DateFormatter, nhưng không cần kế thừa lẫn nhau hoặc một BaseReport chung. Mỗi consumer có thể nhận implementation phù hợp qua constructor.

Cấu trúc này giúp:

- Tái sử dụng logic mà không kế thừa trạng thái không liên quan.
- Thay implementation formatter độc lập.
- Kiểm thử từng lớp với fake formatter.
- Tránh ràng buộc vào thứ tự khởi tạo hoặc phương thức protected của lớp cha.
- Cho phép một lớp kết hợp nhiều collaborator theo nhu cầu.

Composition không tự động tốt hơn kế thừa trong mọi trường hợp. Nếu tạo quá nhiều object nhỏ chỉ để chuyển tiếp một lời gọi, thiết kế có thể khó đọc. Hãy dùng composition khi nó biểu đạt một trách nhiệm cộng tác có ý nghĩa hoặc giúp thay đổi độc lập.

## 7. Chọn giữa hàm, composition, strategy và kế thừa

Có nhiều cách tái sử dụng hoặc mở rộng hành vi. Chọn theo loại quan hệ cần biểu diễn:

| Nhu cầu | Cách thường phù hợp | Lý do |
|---|---|---|
| Chia sẻ phép tính nhỏ, không giữ trạng thái | Hàm dùng chung | Ít coupling và dễ kiểm thử |
| Một lớp cần cộng tác với một thành phần khác | Composition/delegation | Thành phần được thay thế độc lập |
| Nhiều thuật toán có cùng mục tiêu | Strategy qua interface hoặc function type | Consumer chọn hành vi mà không biết chi tiết |
| Một kiểu thực sự là subtype và giữ hợp đồng cha | Kế thừa | Consumer có thể dùng thay thế an toàn |
| Chia sẻ một số thao tác nhưng không có quan hệ subtype | Helper, module hoặc collaborator | Tái sử dụng mà không khẳng định quan hệ kiểu |
| Chia sẻ cấu trúc dữ liệu hoặc quy tắc có vòng đời riêng | Value object hoặc domain service | Đặt trách nhiệm vào abstraction phù hợp |

Ví dụ, nếu các loại phí vận chuyển có cùng hợp đồng quote(shipment), có thể dùng Strategy. Nếu hai đối tượng chỉ cần gọi chung một hàm chuẩn hóa mã, helper thuần có thể đủ. Nếu ExpressShipment thực sự là một ShipmentOption có thể thay thế trong mọi consumer, kế thừa hoặc triển khai interface có thể phù hợp.

## 8. Kiểm tra hợp đồng trước khi cho phép kế thừa

Trước khi tạo lớp con, hãy ghi lại các cam kết của lớp cha:

- Đầu vào hợp lệ và các tiền điều kiện.
- Kết quả, hậu điều kiện và tác dụng phụ.
- Bất biến của trạng thái.
- Ngoại lệ hoặc lỗi có thể phát sinh.
- Vòng đời và thứ tự gọi.
- Các phương thức có thể ghi đè và ý nghĩa của chúng.
- Điều consumer được phép giả định mà không cần biết lớp cụ thể.

Sau đó xem lớp con có giữ các cam kết đó không.

Một số câu hỏi thực tế:

1. Nếu truyền instance lớp con vào mọi hàm nhận lớp cha, các test của consumer có còn đúng không?
2. Lớp con có từ chối đầu vào mà lớp cha chấp nhận không?
3. Lớp con có trả kết quả yếu hơn hoặc thay đổi ý nghĩa thành công không?
4. Lớp con có phá vỡ bất biến mà lớp cha công bố không?
5. Lớp con có yêu cầu consumer gọi thêm một phương thức khởi tạo hoặc tuân theo thứ tự riêng không?
6. Consumer có phải kiểm tra instanceof hoặc loại cụ thể để tránh hành vi bất ngờ không?
7. Lớp con có cần kế thừa trạng thái hoặc phương thức protected không liên quan chỉ để dùng lại một helper?

Nếu consumer phải biết lớp con cụ thể để dùng đúng, quan hệ thay thế đã yếu. Nếu lớp con chỉ muốn một vài phương thức, hãy tách phần dùng chung thành một collaborator hoặc hàm riêng.

## 9. Kế thừa phù hợp khi nào?

Kế thừa vẫn hữu ích khi quan hệ subtype thực sự và hợp đồng ổn định.

Một số dấu hiệu phù hợp:

- Lớp con biểu diễn một trường hợp chuyên biệt của abstraction cha trong miền nghiệp vụ.
- Consumer có thể làm việc với abstraction cha mà không cần biết lớp cụ thể.
- Các lớp con giữ cùng bất biến và cam kết hành vi.
- Phương thức được ghi đè để chuyên biệt hóa hành vi trong giới hạn hợp đồng.
- Lớp cha có API nhỏ, rõ, không để lộ quá nhiều trạng thái nội bộ.
- Thay đổi ở lớp cha không buộc lớp con phụ thuộc vào chi tiết implementation không được công bố.

Ví dụ, các loại Shape bất biến có thể cùng cung cấp area() và perimeter(). Consumer chỉ cần tính toán theo hợp đồng. Hoặc các loại NotificationChannel có thể triển khai cùng một interface send(message) nếu cam kết về kết quả và lỗi được chuẩn hóa rõ.

Trong nhiều trường hợp, triển khai interface (implements) phù hợp hơn kế thừa implementation. Interface có thể mô tả quan hệ thay thế mà không buộc chia sẻ trạng thái hoặc code của lớp cha. Tuy nhiên, interface cũng cần hợp đồng hành vi rõ; cùng chữ ký không bảo đảm cùng ngữ nghĩa.

## 10. Khi lớp con cần hành vi khác biệt

Đôi khi lớp con thực sự là subtype nhưng có hành vi khác. Khác biệt vẫn có thể hợp lệ nếu nằm trong cam kết của abstraction.

Ví dụ, một Clock abstraction có thể có implementation dùng thời gian hệ thống và implementation cố định cho kiểm thử:

~~~ts
interface Clock {
  now(): Date;
}

class SystemClock implements Clock {
  now(): Date {
    return new Date();
  }
}

class FixedClock implements Clock {
  constructor(private readonly instant: Date) {}

  now(): Date {
    return new Date(this.instant.getTime());
  }
}
~~~

Consumer chỉ yêu cầu một giá trị thời gian theo hợp đồng Clock. FixedClock không phải một loại đồng hồ vật lý, nhưng là implementation thay thế cho năng lực mà consumer cần: cung cấp thời điểm hiện tại theo abstraction.

Ví dụ này cũng cho thấy không cần kế thừa class cụ thể để có đa hình. Interface và composition có thể cho phép thay thế implementation mà không chia sẻ code hoặc trạng thái của một lớp cha.

## 11. Rủi ro của kế thừa implementation

Khi lớp con kế thừa cả code và trạng thái, nó có thể bị phụ thuộc vào những chi tiết không được xem là hợp đồng công khai.

**Phụ thuộc protected state.** Lớp con đọc hoặc sửa trường protected của cha. Thay đổi cách cha duy trì trạng thái có thể làm lớp con hỏng.

**Phụ thuộc thứ tự gọi.** Lớp con ghi đè một phương thức nhưng cần gọi super.method() trước hoặc sau. Nếu lớp cha đổi trình tự nội bộ, hành vi lớp con có thể sai.

**Ghi đè phương thức không phù hợp.** Lớp con thay đổi ngữ nghĩa một thao tác mà consumer của lớp cha dựa vào.

**Kế thừa phương thức không cần thiết.** Lớp con nhận một API rộng, trong đó nhiều phương thức không có ý nghĩa đối với nó.

**Thay đổi lớp cha lan rộng.** Một chỉnh sửa nhằm phục vụ lớp con A có thể làm lớp con B thay đổi hành vi.

**Khó kiểm thử độc lập.** Muốn kiểm tra lớp con phải khởi tạo hoặc mô phỏng nhiều trạng thái của lớp cha.

Nếu lớp con chỉ cần một thuật toán nội bộ, hãy tách thuật toán thành helper hoặc collaborator. Nếu nó cần mở rộng một quy trình, có thể truyền callback, strategy hoặc dùng composition để biểu diễn điểm biến đổi.

## 12. Refactor từ kế thừa để tái sử dụng sang composition

Giả sử ban đầu có lớp cơ sở chỉ để chia sẻ cách tính thuế:

~~~ts
class BaseInvoice {
  protected calculateTax(amount: number): number {
    return amount * 0.1;
  }
}

class DomesticInvoice extends BaseInvoice {
  total(amount: number): number {
    return amount + this.calculateTax(amount);
  }
}

class ExportInvoice extends BaseInvoice {
  total(amount: number): number {
    return amount + this.calculateTax(amount);
  }
}
~~~

Nếu hai loại hóa đơn không phải subtype của cùng một hợp đồng nghiệp vụ hoặc chính sách thuế có thể thay đổi độc lập, kế thừa chỉ để dùng lại phương thức có thể không cần thiết.

Có thể tách phép tính:

~~~ts
type TaxCalculator = (amountMinor: number) => number;

const standardTax: TaxCalculator = amountMinor =>
  Math.round(amountMinor * 0.1);

class DomesticInvoice {
  constructor(private readonly calculateTax: TaxCalculator) {}

  total(amountMinor: number): number {
    return amountMinor + this.calculateTax(amountMinor);
  }
}

class ExportInvoice {
  constructor(private readonly calculateTax: TaxCalculator) {}

  total(amountMinor: number): number {
    return amountMinor + this.calculateTax(amountMinor);
  }
}
~~~

Hoặc nếu có nhiều chính sách thuế với cấu hình và dữ liệu riêng, có thể dùng interface:

~~~ts
interface TaxPolicy {
  calculate(amountMinor: number, destination: string): number;
}

class DomesticTaxPolicy implements TaxPolicy {
  calculate(amountMinor: number): number {
    return Math.round(amountMinor * 0.1);
  }
}

class ExportTaxPolicy implements TaxPolicy {
  calculate(amountMinor: number, destination: string): number {
    return destination === "partner-zone"
      ? 0
      : Math.round(amountMinor * 0.05);
  }
}
~~~

Các lớp hóa đơn nhận chính sách phù hợp qua constructor. Khi chính sách thay đổi, có thể cập nhật hoặc thay thế implementation mà không thay đổi quan hệ kiểu của invoice.

Ví dụ đơn giản hóa không thay thế yêu cầu pháp lý hoặc quy tắc thuế thật. Nó minh họa cách đặt thuật toán dùng chung sau một hợp đồng riêng thay vì buộc các lớp kế thừa một base class chỉ để lấy lại phương thức.

## 13. Quy trình quyết định

Khi chuẩn bị dùng kế thừa, hãy đi theo trình tự:

1. **Xác định mục tiêu:** cần biểu diễn quan hệ subtype hay chỉ muốn tránh lặp mã?
2. **Viết hợp đồng cha:** ghi các đầu vào, kết quả, bất biến và hành vi mà consumer dựa vào.
3. **Kiểm tra khả năng thay thế:** xác định lớp con có giữ nguyên cam kết đó trong mọi ngữ cảnh hợp lệ không.
4. **Kiểm tra trạng thái kế thừa:** lớp con có cần trường hoặc phương thức protected không thuộc trách nhiệm của nó không?
5. **Tìm lựa chọn khác:** xem hàm dùng chung, composition, delegation hoặc Strategy có biểu đạt rõ hơn không?
6. **Chọn quan hệ nhỏ nhất:** chỉ dùng kế thừa khi subtype có ý nghĩa; dùng composition khi cần cộng tác hoặc tái sử dụng.
7. **Kiểm thử consumer:** chạy cùng kiểm thử với các implementation thay thế để phát hiện vi phạm hợp đồng.
8. **Theo dõi chi phí thay đổi:** đánh giá liệu thay đổi ở lớp cha có buộc các lớp con sửa theo vì chi tiết nội bộ hay không.

## 14. Kiểm thử khả năng thay thế và tái sử dụng

Đối với kế thừa kiểu, nên có kiểm thử hành vi chung cho mọi implementation của abstraction. Ví dụ, tất cả Shape phải trả diện tích không âm và tuân theo các quy tắc định nghĩa trong hợp đồng. Mọi PaymentMethod phải biểu diễn accepted, declined và pending theo cùng ngữ nghĩa mà consumer sử dụng.

Có thể xây dựng một bộ kiểm thử dùng chung:

~~~ts
function verifyShape(shape: Shape): void {
  if (shape.area() < 0) {
    throw new Error("Area must not be negative");
  }
}

const shapes: Shape[] = [
  new RectangleShape(4, 5),
  new SquareShape(3)
];

for (const shape of shapes) {
  verifyShape(shape);
}
~~~

Bộ kiểm thử này chỉ xác nhận một phần hợp đồng. Trong hệ thống thật, cần kiểm tra đầy đủ tiền điều kiện, hậu điều kiện và các trường hợp biên.

Đối với composition hoặc helper dùng chung, hãy kiểm thử riêng collaborator và consumer:
- Helper hoặc strategy thực hiện đúng quy tắc của nó.
- Consumer truyền đúng dữ liệu và xử lý kết quả.
- Thay implementation không làm consumer thay đổi nếu hợp đồng vẫn giữ nguyên.
- Không có trạng thái mutable dùng chung bị sửa ngoài ý muốn.

Kiểm thử không nên khóa vào việc code dùng extends hay new. Hãy xác nhận quan hệ và hành vi mà thiết kế cam kết.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Kế thừa chỉ để dùng lại một vài phương thức | Lớp con nhận thêm trạng thái và hợp đồng không liên quan | Tách helper hoặc dùng composition |
| Cho rằng quan hệ thực tế luôn là quan hệ subtype trong code | API có thể không cho phép thay thế an toàn | Kiểm tra hợp đồng và hành vi consumer |
| Ghi đè phương thức làm tăng tiền điều kiện | Consumer của lớp cha gặp lỗi với đầu vào hợp lệ | Giữ cam kết đầu vào của abstraction |
| Lớp con bỏ bớt kết quả hoặc bảo đảm của lớp cha | Vi phạm LSP | Giữ hậu điều kiện hoặc thiết kế abstraction khác |
| Dùng base class quá rộng | Thay đổi lớp cha lan sang nhiều lớp con | Thu nhỏ abstraction và giới hạn trạng thái kế thừa |
| Chỉ kiểm thử lớp con riêng lẻ | Bỏ sót việc thay thế trong ngữ cảnh consumer | Chạy bộ kiểm thử hợp đồng chung |
| Tạo composition quá vụn | Nhiều lớp chuyển tiếp làm luồng xử lý khó đọc | Chỉ tách collaborator có trách nhiệm có ý nghĩa |
| Xem interface là bảo đảm hành vi | Các implementation cùng chữ ký nhưng khác ngữ nghĩa | Ghi và kiểm thử hợp đồng hành vi |

## 16. Checklist review kế thừa

Trước khi chấp nhận một quan hệ kế thừa, hãy hỏi:

- [ ] Lớp con có thật sự là một trường hợp thay thế được của abstraction cha không?
- [ ] Consumer có thể dùng lớp con mà không cần kiểm tra loại cụ thể không?
- [ ] Lớp con có giữ tiền điều kiện, hậu điều kiện và bất biến của lớp cha không?
- [ ] Lớp con có thêm điều kiện đầu vào hoặc thay đổi ý nghĩa kết quả không?
- [ ] Lớp con có phụ thuộc vào protected state hoặc thứ tự gọi nội bộ không?
- [ ] Lớp con có kế thừa nhiều phương thức không liên quan chỉ để dùng lại một phần nhỏ không?
- [ ] Một hàm, collaborator hoặc Strategy có thể đáp ứng nhu cầu tái sử dụng đơn giản hơn không?
- [ ] Có kiểm thử chung để xác nhận các implementation thay thế giữ đúng hợp đồng không?
- [ ] Thay đổi ở lớp cha có khả năng buộc lớp con sửa theo vì chi tiết triển khai không?

## Kết luận

Kế thừa kiểu biểu diễn quan hệ thay thế: lớp con phải giữ các cam kết mà consumer của lớp cha dựa vào. Tái sử dụng mã chỉ cần chia sẻ một phần logic và không đòi hỏi quan hệ subtype. Dùng kế thừa chỉ để lấy lại vài phương thức có thể khiến lớp con nhận thêm trạng thái, API và bất biến không phù hợp, đồng thời tạo coupling với lớp cha. Hãy kiểm tra LSP và hợp đồng hành vi trước khi thiết lập quan hệ kế thừa; nếu mục tiêu chỉ là chia sẻ thuật toán hoặc cộng tác, cân nhắc hàm, composition, delegation hoặc Strategy. Cách chọn đúng giúp giới hạn tác động khi thay đổi và giữ các thành phần có thể thay thế theo hợp đồng rõ ràng.
