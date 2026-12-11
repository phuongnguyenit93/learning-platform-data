# Phụ thuộc giữa lớp con với hợp đồng và chi tiết của lớp cha

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Nhận diện những loại phụ thuộc mà lớp con kế thừa từ lớp cha.
- Phân biệt phụ thuộc vào hợp đồng hành vi với phụ thuộc vào chi tiết triển khai.
- Giải thích vấn đề fragile base class và cách thay đổi lớp cha có thể làm hỏng lớp con.
- Đánh giá khả năng thay thế lớp con theo Liskov Substitution Principle (LSP).
- Chọn giữa kế thừa và composition dựa trên quan hệ nghiệp vụ, mức độ ổn định và nhu cầu thay đổi.
- Giảm coupling bằng cách làm rõ extension point, dùng interface và chuyển hành vi biến động sang collaborator.

## 1. Kế thừa tạo ra một quan hệ phụ thuộc

Kế thừa cho phép lớp con nhận thuộc tính và hành vi từ lớp cha, đồng thời có thể bổ sung hoặc ghi đè một phần hành vi. Cơ chế này giúp tái sử dụng mã và biểu diễn quan hệ phân loại, nhưng cũng tạo ra một hợp đồng giữa hai lớp.

Khi một lớp con kế thừa lớp cha, nó có thể phụ thuộc vào:

- **Hợp đồng công khai:** các phương thức, kiểu dữ liệu, kết quả và lỗi mà lớp cha cam kết với caller.
- **Hợp đồng mở rộng:** các phương thức protected, abstract, virtual hoặc hook mà lớp cha cho phép lớp con ghi đè hay gọi.
- **Bất biến:** các điều kiện về trạng thái mà lớp cha yêu cầu phải luôn đúng.
- **Vòng đời:** thứ tự constructor, khởi tạo, gọi hook, xử lý lỗi và giải phóng tài nguyên.
- **Chi tiết triển khai:** trường protected, cấu trúc dữ liệu, thứ tự gọi phương thức nội bộ hoặc giả định về cách lớp cha hoạt động.

Một lớp con có thể biên dịch thành công sau khi lớp cha thay đổi nhưng vẫn hoạt động sai vì nó dựa vào một giả định hành vi không được thể hiện rõ trong chữ ký phương thức.

Đây là một dạng coupling đáng chú ý trong thiết kế phần mềm: lớp con có thể không gọi trực tiếp nhiều module khác, nhưng lại gắn chặt với cấu trúc và quyết định của lớp cha. Khi lớp cha thay đổi, phạm vi ảnh hưởng có thể lan đến mọi lớp con.

## 2. Hai loại phụ thuộc của lớp con

### 2.1. Phụ thuộc vào hợp đồng của lớp cha

Hợp đồng mô tả những gì lớp cha cam kết với bên sử dụng hoặc lớp con. Nó bao gồm:

- Tên và chữ ký phương thức.
- Ý nghĩa của tham số và giá trị trả về.
- Điều kiện đầu vào hợp lệ.
- Kết quả và tác dụng phụ được bảo đảm.
- Các loại lỗi có thể phát sinh.
- Trạng thái mà phương thức được phép thay đổi.

Ví dụ, nếu lớp cha định nghĩa phương thức `save()` với cam kết lưu dữ liệu bền vững trước khi trả về, lớp con phải giữ ngữ nghĩa đó. Một lớp con trả về ngay khi chỉ đưa dữ liệu vào bộ nhớ đệm sẽ vi phạm hợp đồng, dù chữ ký phương thức giống hệt.

Phụ thuộc vào hợp đồng là điều bình thường và cần thiết. Vấn đề xuất hiện khi hợp đồng không rõ, thay đổi tùy tiện hoặc yêu cầu lớp con biết quá nhiều về cách lớp cha thực hiện công việc.

### 2.2. Phụ thuộc vào chi tiết triển khai

Chi tiết triển khai là những quyết định bên trong lớp cha mà lớp con không nên phải dựa vào nếu chúng không được công bố như extension point ổn định.

Ví dụ:

- Lớp con truy cập trực tiếp một trường protected chứa danh sách mutable.
- Lớp con giả định lớp cha luôn gọi hook A trước hook B.
- Lớp con gọi một phương thức protected chỉ được dùng trong một giai đoạn khởi tạo cụ thể.
- Lớp con phụ thuộc vào cách lớp cha lưu cache hoặc quản lý transaction.
- Lớp con giả định một phương thức nội bộ luôn được gọi đúng một lần.

Các chi tiết này có thể thay đổi khi lớp cha được tối ưu hoặc tái cấu trúc. Nếu lớp con phụ thuộc vào chúng, thay đổi nội bộ của lớp cha trở thành thay đổi có ảnh hưởng đến consumer.

## 3. Ví dụ: lớp con phụ thuộc vào trạng thái và thuật toán của lớp cha

Giả sử một hệ thống xuất báo cáo có lớp cơ sở:

~~~ts
type ReportRow = {
  id: string;
  amount: number;
};

abstract class BaseReportExporter {
  protected output: string[] = [];

  export(rows: readonly ReportRow[]): string {
    this.output = [];
    this.writeHeader();

    for (const row of rows) {
      this.writeRow(row);
    }

    return this.output.join("\n");
  }

  protected abstract writeHeader(): void;
  protected abstract writeRow(row: ReportRow): void;
}
~~~

Lớp con CSV có thể sử dụng trực tiếp trạng thái protected:

~~~ts
class CsvReportExporter extends BaseReportExporter {
  protected writeHeader(): void {
    this.output.push("id,amount");
  }

  protected writeRow(row: ReportRow): void {
    this.output.push(row.id + "," + row.amount);
  }
}
~~~

Thiết kế này hoạt động, nhưng lớp con phụ thuộc vào việc lớp cha lưu kết quả trong một mảng chuỗi tên là `output`. Nếu lớp cha chuyển sang ghi trực tiếp vào stream để xử lý tệp lớn, nó có thể thay trường này bằng một writer riêng tư. Khi đó, lớp con không còn biên dịch được hoặc phải sửa theo chi tiết mới.

Ngay cả khi lớp cha giữ nguyên trường `output`, thay đổi thứ tự gọi hook cũng có thể phá hành vi. Ví dụ, nếu lớp cha xóa nội dung sau khi gọi `writeHeader()`, header do lớp con ghi sẽ biến mất. Nếu lớp cha gọi `writeRow()` theo từng batch hoặc song song, lớp con có thể không còn hoạt động đúng với giả định về thứ tự.

Đây là coupling vào cả trạng thái nội bộ và vòng đời thuật toán của lớp cha.

## 4. Fragile base class: khi thay đổi lớp cha làm hỏng lớp con

**Fragile base class problem** là tình huống một thay đổi có vẻ an toàn trong lớp cha làm thay đổi hành vi hoặc phá vỡ các lớp con vốn dựa trên những giả định không được bảo vệ trong hợp đồng.

Một lớp cha có thể được nhiều lớp con sử dụng. Khi nhóm phát triển thêm tính năng, sửa hiệu năng hoặc thay đổi cách tổ chức nội bộ, những lớp con đó có thể bị ảnh hưởng ngoài dự kiến.

Ví dụ, phiên bản đầu của lớp cha gọi hai hook theo thứ tự:

1. `writeHeader()`
2. `writeRow()` cho từng dòng

Một lớp con có thể ghi metadata trong `writeHeader()` và giả định rằng sau đó dữ liệu sẽ được nối thêm. Phiên bản mới của lớp cha có thể gọi `writeHeader()` sau khi đã xử lý các dòng để hỗ trợ một định dạng khác. Chữ ký phương thức không thay đổi, nhưng lớp con tạo ra kết quả sai.

Những dấu hiệu thường gặp:

- Lớp con phải biết thứ tự gọi các phương thức protected.
- Lớp con cần gọi `super` đúng vị trí để tránh bỏ qua bước khởi tạo hoặc dọn dẹp.
- Một thay đổi trường protected làm hỏng nhiều lớp con.
- Lớp cha thêm một lời gọi nội bộ khiến override của lớp con được thực thi trong trạng thái khác trước.
- Lớp con ghi đè một phương thức chỉ vì cần thay một bước nhỏ, nhưng phải sao chép gần như toàn bộ thuật toán của lớp cha.

Vấn đề không nằm ở việc lớp cha không được thay đổi. Vấn đề là ranh giới mở rộng không xác định rõ phần nào ổn định và phần nào có thể thay đổi độc lập.

## 5. Lớp con phụ thuộc vào hợp đồng hành vi: Liskov Substitution Principle

Liskov Substitution Principle (LSP) yêu cầu đối tượng của lớp con có thể được dùng ở nơi mong đợi lớp cha mà vẫn giữ đúng các cam kết hành vi của hợp đồng.

Điều này có nghĩa lớp con không nên:

- Đặt điều kiện đầu vào chặt hơn mức lớp cha đã cam kết.
- Làm yếu kết quả hoặc bảo đảm mà lớp cha hứa cung cấp.
- Vi phạm bất biến mà caller dựa vào.
- Thay đổi ý nghĩa của phương thức theo cách khiến caller không còn sử dụng thay thế được.

Ví dụ kinh điển là `Square` kế thừa `Rectangle`. Nếu `Rectangle` cho phép caller đặt chiều rộng và chiều cao độc lập, nhưng `Square` buộc hai chiều luôn bằng nhau, một thao tác hợp lệ với rectangle có thể tạo kết quả bất ngờ khi đối tượng thực tế là square.

~~~ts
class Rectangle {
  constructor(
    protected width: number,
    protected height: number,
  ) {}

  setWidth(value: number): void {
    this.width = value;
  }

  setHeight(value: number): void {
    this.height = value;
  }

  area(): number {
    return this.width * this.height;
  }
}

class Square extends Rectangle {
  setWidth(value: number): void {
    this.width = value;
    this.height = value;
  }

  setHeight(value: number): void {
    this.width = value;
    this.height = value;
  }
}
~~~

Caller có thể viết:

~~~ts
function resizeRectangle(rectangle: Rectangle): void {
  rectangle.setWidth(10);
  rectangle.setHeight(5);
  // Caller kỳ vọng diện tích bằng 50.
}
~~~

Nếu truyền `Square`, diện tích cuối cùng có thể là 25 thay vì 50. Square không thay thế được Rectangle theo hợp đồng mà caller đang sử dụng.

Bài học là quan hệ “là một” trong ngôn ngữ tự nhiên chưa đủ để chứng minh kế thừa là phù hợp. Cần kiểm tra khả năng thay thế về hành vi, không chỉ sự tương đồng về thuộc tính.

## 6. Protected không có nghĩa là chi tiết đã được che giấu

Protected thường được xem là phạm vi dành cho lớp con. Nhưng khi một trường hoặc phương thức được đánh dấu protected, nó trở thành một phần của hợp đồng mở rộng mà các lớp con có thể phụ thuộc.

Ví dụ, nếu lớp cha công bố `protected cache`, lớp con có thể bắt đầu đọc, ghi hoặc thay đổi cache. Sau đó, việc đổi cache thành cấu trúc khác sẽ ảnh hưởng đến các lớp con dù không có consumer bên ngoài nào truy cập trực tiếp trường đó.

Trước khi đưa một thành viên thành protected, hãy hỏi:

- Lớp con thực sự cần khả năng nào?
- Có thể cung cấp một hook hoặc phương thức protected nhỏ hơn không?
- Trạng thái có cần được truy cập trực tiếp hay chỉ cần một thao tác có kiểm soát?
- Thành viên này có phải cam kết ổn định qua các phiên bản không?
- Nếu thay đổi cách triển khai, có thể giữ nguyên hành vi của extension point không?

Một phương thức protected như `appendLine()` thường tạo ranh giới tốt hơn việc cho lớp con sửa trực tiếp mảng nội bộ. Tuy nhiên, cả phương thức protected cũng cần hợp đồng: khi nào được gọi, có thể gọi bao nhiêu lần, lỗi được xử lý thế nào và trạng thái nào được phép thay đổi.

## 7. Constructor, vòng đời và lời gọi super cũng là phụ thuộc

Lớp con chịu ảnh hưởng từ cách lớp cha khởi tạo và kết thúc vòng đời.

### 7.1. Constructor của lớp cha

Constructor của lớp con thường phải gọi constructor lớp cha và cung cấp các tham số cần thiết. Nếu lớp cha thêm một dependency bắt buộc hoặc thay đổi cách khởi tạo, tất cả lớp con có thể phải cập nhật.

Một constructor lớp cha làm quá nhiều công việc, chẳng hạn gọi mạng, đọc tệp hoặc đăng ký callback, khiến việc tạo lớp con khó kiểm thử và có tác dụng phụ khó kiểm soát.

Nên giữ constructor tập trung vào việc thiết lập bất biến cần thiết. Các thao tác khởi tạo phụ thuộc môi trường có thể được chuyển sang factory, composition root hoặc một bước khởi động có hợp đồng rõ.

### 7.2. Thứ tự gọi super

Khi override phương thức, lớp con có thể phải gọi `super.method()` để giữ hành vi của lớp cha. Nhưng nếu không rõ có bắt buộc gọi hay không, gọi trước hay sau phần mở rộng, lớp con sẽ dựa vào một quy ước ngầm.

Ví dụ, một hook có thể yêu cầu lớp con gọi `super.initialize()` trước khi truy cập trạng thái. Nếu lớp con quên, hành vi sẽ sai; nếu lớp cha thay đổi thứ tự khởi tạo, lớp con cũng có thể bị ảnh hưởng.

Hãy làm rõ thứ tự trong hợp đồng hoặc cung cấp API mở rộng mà lớp cha kiểm soát việc gọi phần chung.

### 7.3. Dispose và tài nguyên

Nếu lớp cha sở hữu file handle, stream hoặc connection, lớp con cần hiểu rõ trách nhiệm giải phóng. Override phương thức dispose nhưng quên gọi `super.dispose()` có thể làm rò tài nguyên. Ngược lại, gọi giải phóng hai lần có thể gây lỗi nếu hợp đồng không hỗ trợ idempotent disposal.

Quyền sở hữu tài nguyên nên được xác định rõ. Khi lớp con không cần quản lý trực tiếp tài nguyên của lớp cha, composition hoặc dependency injection thường làm ranh giới sở hữu dễ hiểu hơn.

## 8. Khi nào kế thừa là lựa chọn phù hợp?

Kế thừa vẫn hữu ích khi có quan hệ subtype thật sự và hợp đồng của lớp cha đủ ổn định.

Có thể cân nhắc kế thừa khi:

- Lớp con thực sự có thể thay thế lớp cha theo LSP.
- Lớp cha đại diện cho một abstraction có ý nghĩa trong domain.
- Hành vi chung và bất biến chung có cùng một chủ sở hữu.
- Extension point được thiết kế rõ, có tài liệu và có kiểm thử.
- Nhóm kiểm soát được các lớp con và có thể cập nhật chúng khi hợp đồng thay đổi.
- Mức độ tái sử dụng hành vi đủ lớn để đáng với coupling của hierarchy.

Ví dụ, các loại biểu thức trong một ngôn ngữ nhỏ có thể kế thừa từ một abstraction `Expression` nếu tất cả đều thực hiện cùng hợp đồng đánh giá, kiểu kết quả và hành vi lỗi. Mỗi loại biểu thức bổ sung cách tính riêng nhưng vẫn thay thế được ở nơi cần một Expression.

## 9. Khi nào nên dùng composition thay cho kế thừa?

Composition phù hợp khi một lớp cần sử dụng hành vi của thành phần khác nhưng không phải là một subtype của nó, hoặc khi hành vi cần thay đổi độc lập.

Trong ví dụ xuất báo cáo, CSV và JSON là các định dạng khác nhau. Chúng không nhất thiết là các loại “bộ xuất báo cáo” có cùng vòng đời nội bộ; chúng có thể là các chiến lược định dạng được sử dụng bởi một exporter.

Ta có thể tách định dạng thành collaborator:

~~~ts
interface ReportFormat {
  header(): string;
  formatRow(row: ReportRow): string;
}

class CsvFormat implements ReportFormat {
  header(): string {
    return "id,amount";
  }

  formatRow(row: ReportRow): string {
    return row.id + "," + row.amount;
  }
}

class JsonLinesFormat implements ReportFormat {
  header(): string {
    return "";
  }

  formatRow(row: ReportRow): string {
    return JSON.stringify(row);
  }
}

class ReportExporter {
  constructor(private readonly format: ReportFormat) {}

  export(rows: readonly ReportRow[]): string {
    const lines = rows.map((row) => this.format.formatRow(row));
    const header = this.format.header();
    return [header, ...lines].filter((line) => line.length > 0).join("\n");
  }
}
~~~

Giờ đây, `ReportExporter` phụ thuộc vào hợp đồng `ReportFormat`. Thay đổi cách tạo CSV không buộc thay đổi thuật toán điều phối export. Có thể thêm định dạng mới bằng implementation khác mà không tạo thêm lớp con phụ thuộc vào trạng thái nội bộ của exporter.

Composition cũng cho phép thay hành vi tại runtime, kết hợp nhiều collaborator hoặc kiểm thử từng phần độc lập. Đổi lại, hệ thống có thêm đối tượng và điểm lắp ghép; cần giữ hợp đồng đủ nhỏ và có ý nghĩa.

## 10. Kế thừa interface và kế thừa implementation

Cần phân biệt hai cách chia sẻ:

- **Kế thừa interface hoặc abstraction:** lớp cam kết cung cấp một tập hành vi được định nghĩa bởi hợp đồng.
- **Kế thừa implementation:** lớp con nhận mã và trạng thái từ lớp cha, có thể override hoặc sử dụng các chi tiết được bảo vệ.

Kế thừa interface thường tạo ít phụ thuộc vào chi tiết hơn vì không bắt buộc dùng chung cách triển khai. Tuy nhiên, nó vẫn cần tuân thủ ngữ nghĩa hợp đồng. Nếu interface quá rộng hoặc chứa kiểu dữ liệu đặc thù của provider, coupling vẫn có thể cao.

Kế thừa implementation có thể giảm lặp mã, nhưng làm lớp con phụ thuộc vào cấu trúc và vòng đời của lớp cha. Chỉ nên mở rộng một lớp cụ thể khi các điểm mở rộng được thiết kế như một phần có chủ đích của API.

Một interface nhỏ theo nhu cầu consumer thường là ranh giới tốt hơn một lớp cơ sở lớn chứa nhiều hook và trạng thái protected.

## 11. Phân tích tác động khi lớp cha thay đổi

Giả sử `BaseReportExporter` được thay đổi để ghi dữ liệu theo stream thay vì lưu toàn bộ kết quả trong mảng. Trước khi sửa, hãy xác định lớp con phụ thuộc vào điều gì.

| Điểm phụ thuộc | Câu hỏi phân tích | Rủi ro khi lớp cha thay đổi |
| --- | --- | --- |
| Public method | Chữ ký và ngữ nghĩa có giữ nguyên không? | Caller hoặc lớp con không còn dùng được như trước. |
| Protected field | Lớp con có đọc/ghi trực tiếp không? | Đổi kiểu hoặc quyền truy cập có thể phá lớp con. |
| Protected hook | Hook được gọi khi nào và bao nhiêu lần? | Thay thứ tự hoặc tần suất có thể đổi hành vi. |
| Constructor | Tham số và bất biến khởi tạo có đổi không? | Lớp con không khởi tạo được hoặc thiếu trạng thái. |
| Super call | Lớp con có phụ thuộc vào thứ tự gọi không? | Bỏ hoặc chuyển lời gọi có thể làm mất bước quan trọng. |
| Resource lifecycle | Ai sở hữu và giải phóng tài nguyên? | Rò tài nguyên hoặc giải phóng sai thời điểm. |
| Exception behavior | Loại lỗi và thời điểm phát sinh có đổi không? | Lớp con xử lý lỗi không còn đúng. |

Một quy trình đánh giá có thể là:

1. Tìm tất cả lớp con và ghi nhận những thành viên lớp cha mà chúng sử dụng.
2. Phân loại phụ thuộc vào public contract, protected extension point và implementation detail.
3. Xác định bất biến và thứ tự gọi mà mỗi lớp con giả định.
4. Mô tả thay đổi lớp cha dự kiến và dự đoán lớp con nào có thể bị ảnh hưởng.
5. Chạy kiểm thử hợp đồng và kiểm thử hành vi của từng lớp con.
6. Nếu phụ thuộc vào chi tiết nội bộ quá lớn, thiết kế lại extension point hoặc chuyển hành vi sang composition.

Không chỉ tìm tên phương thức được override. Cần kiểm tra cả trường protected, constructor, super call và giả định về trạng thái.

## 12. Kiểm thử hợp đồng của lớp cha và lớp con

Kiểm thử tốt nên tập trung vào hành vi mà caller có quyền dựa vào, thay vì xác minh cấu trúc nội bộ của hierarchy.

### 12.1. Contract test cho lớp cha

Định nghĩa các hành vi được cam kết: kết quả, lỗi, bất biến, tác dụng phụ và vòng đời. Nếu nhiều lớp con được kỳ vọng thay thế nhau, chạy cùng bộ contract test trên từng implementation.

Ví dụ, nếu mọi exporter phải tạo output có header và một dòng cho mỗi bản ghi, test nên xác minh nội dung đầu ra và quy tắc encoding theo hợp đồng.

### 12.2. Kiểm thử khả năng thay thế

Đặt từng lớp con vào cùng một ngữ cảnh sử dụng lớp cha. Kiểm tra các điều kiện đầu vào hợp lệ, kết quả và lỗi. Nếu một lớp con cần caller kiểm tra loại cụ thể trước khi gọi hoặc có hành vi khác đáng kể, hierarchy có thể không đáp ứng LSP.

### 12.3. Kiểm thử extension point

Nếu lớp cha được thiết kế để mở rộng qua hook, kiểm thử:

- Hook được gọi đúng thời điểm và số lần.
- Trạng thái cần thiết đã sẵn sàng khi hook chạy.
- Lớp con không phải truy cập trường nội bộ để hoàn thành công việc.
- Thay đổi trong thuật toán chung không làm đổi hợp đồng hook.

### 12.4. Kiểm thử qua composition

Với thiết kế composition, kiểm thử consumer bằng fake collaborator. Kiểm thử implementation của collaborator riêng theo hợp đồng. Nhờ đó, thay đổi thuật toán hoặc thư viện bên trong ít buộc test của consumer phải sửa.

Tránh test chỉ xác minh một phương thức private được gọi bao nhiêu lần nếu điều đó không phải cam kết quan sát được. Test quá sát cấu trúc nội bộ dễ hỏng khi refactor mà hành vi bên ngoài vẫn đúng.

## 13. Quy trình giảm coupling trong một hierarchy hiện có

Khi lớp con phụ thuộc quá nhiều vào lớp cha, có thể cải thiện theo các bước:

1. **Lập danh sách lớp con:** xác định toàn bộ lớp kế thừa và mục đích của từng lớp.
2. **Lập bản đồ phụ thuộc:** tìm public/protected members, trường trạng thái, hook, constructor và lời gọi super.
3. **Kiểm tra LSP:** xác minh lớp con có thể thay thế lớp cha trong các ngữ cảnh hợp lệ hay không.
4. **Xác định quyết định biến động:** tìm phần thuật toán, trạng thái hoặc quy trình có thể thay đổi độc lập.
5. **Thu hẹp hợp đồng mở rộng:** thay trường protected bằng phương thức có kiểm soát; tài liệu hóa hook và bất biến.
6. **Tách hành vi:** chuyển thuật toán hoặc chính sách biến động sang interface/collaborator riêng.
7. **Dùng composition và DI:** truyền implementation qua constructor hoặc factory tại composition root.
8. **Giữ compatibility có chủ đích:** nếu có nhiều lớp con bên ngoài module, lập kế hoạch chuyển đổi và phiên bản hóa API.
9. **Kiểm thử hợp đồng:** chạy cùng bộ test trên implementation cũ và mới, kiểm tra hành vi quan sát được.
10. **Loại bỏ abstraction cũ khi an toàn:** chỉ xóa đường kế thừa sau khi các consumer đã chuyển đổi và không còn phụ thuộc.

Không cần chuyển mọi hierarchy sang composition. Hãy ưu tiên các điểm mà lớp con thường xuyên phải sửa theo thay đổi của lớp cha hoặc nơi quan hệ subtype không phản ánh đúng nghiệp vụ.

## 14. Những sai lầm thường gặp

**Dùng kế thừa chỉ để tái sử dụng vài dòng mã.** Nếu lớp con không thực sự là subtype hoặc không thể thay thế lớp cha, composition thường diễn đạt quan hệ rõ hơn.

**Mở quá nhiều trường protected.** Lớp con có thể dựa vào trạng thái nội bộ và làm cho việc thay đổi lớp cha trở nên khó khăn. Ưu tiên API mở rộng nhỏ và có hợp đồng.

**Override phương thức nhưng sao chép gần như toàn bộ thuật toán của lớp cha.** Lớp con phụ thuộc vào chi tiết cũ và sẽ khó theo kịp khi lớp cha thay đổi. Tách phần biến động thành collaborator.

**Gọi super theo quy ước ngầm.** Nếu thứ tự gọi không rõ, lớp con có thể bỏ qua bước khởi tạo hoặc dọn dẹp. Hãy định nghĩa rõ hợp đồng hoặc để lớp cha điều phối hook.

**Giả định mọi quan hệ “is-a” đều phù hợp.** Ngôn ngữ tự nhiên không đủ để chứng minh khả năng thay thế. Cần kiểm tra hành vi theo LSP.

**Đưa mọi hành vi vào interface lớn.** Interface rộng có thể tạo coupling tương tự lớp cha lớn. Chia capability theo vai trò thực sự cần thiết.

**Chuyển sang composition nhưng vẫn chia sẻ trạng thái mutable không kiểm soát.** Composition không tự động loại bỏ coupling. Collaborator vẫn cần quyền sở hữu, hợp đồng và đồng bộ hóa rõ ràng.

## 15. Checklist review

- Quan hệ kế thừa có biểu diễn một subtype thực sự không?
- Lớp con có thể thay thế lớp cha mà caller không phải kiểm tra loại cụ thể không?
- Lớp con phụ thuộc vào những public và protected members nào?
- Có trường protected hoặc cấu trúc dữ liệu nội bộ bị lớp con truy cập trực tiếp không?
- Hợp đồng của hook có xác định thời điểm, số lần gọi và trạng thái sẵn sàng không?
- Lớp con có phải gọi super theo một thứ tự ngầm không?
- Thay đổi lớp cha có thể làm thay đổi hành vi lớp con dù chữ ký không đổi không?
- Constructor và disposal có quyền sở hữu tài nguyên rõ ràng không?
- Hành vi biến động có thể được tách thành collaborator qua composition không?
- Có contract test và test khả năng thay thế cho các lớp con không?
- Việc refactor có kế hoạch tương thích cho các consumer bên ngoài không?

Kế thừa tạo ra phụ thuộc cả vào hợp đồng hành vi lẫn các quyết định triển khai của lớp cha. Khi lớp con dựa vào trạng thái protected, thứ tự hook hoặc vòng đời không được bảo vệ, một thay đổi nội bộ có thể gây lỗi dây chuyền. Hãy giữ hierarchy cho những quan hệ subtype có hợp đồng ổn định; dùng composition khi cần tái sử dụng hoặc thay đổi hành vi độc lập. Ranh giới rõ ràng cùng kiểm thử hợp đồng giúp lớp cha và lớp con tiến hóa an toàn hơn.
