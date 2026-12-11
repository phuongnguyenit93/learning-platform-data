# Liên kết điều khiển qua cờ và chỉ thị cách xử lý

Một hàm nhận tham số để biết dữ liệu cần xử lý là điều bình thường. Tuy nhiên, nếu tham số được truyền vào chủ yếu để ra lệnh cho thành phần nhận phải chọn nhánh xử lý, thuật toán hoặc hành động nội bộ nào, quan hệ đó có thể tạo ra **liên kết điều khiển (control coupling)**.

Ví dụ, lời gọi `sendNotification(message, true)` không cho biết giá trị `true` mô tả điều gì. Nếu nó có nghĩa là “gửi khẩn cấp”, bên gọi đang phải hiểu một quy tắc xử lý bên trong dịch vụ thông báo. Khi dịch vụ thay đổi cách phân loại mức ưu tiên hoặc cách gửi, các bên gọi có thể phải sửa theo. Thiết kế liên kết lỏng cần làm rõ ai sở hữu quyết định và giới hạn phần mã phải biết về quyết định đó.

## 1. Liên kết điều khiển là gì?

Liên kết điều khiển xuất hiện khi một thành phần truyền cho thành phần khác một giá trị có ý nghĩa điều khiển hành vi của bên nhận. Bên nhận diễn giải giá trị đó rồi chọn cách thực hiện, thường bằng điều kiện hoặc nhánh rẽ.

Ví dụ:

~~~ts
renderReport(report, "PDF");
sendNotification(message, true);
processOrder(order, 2);
~~~

Trong các lời gọi này, tham số thứ hai hoặc thứ ba có thể là chỉ thị:

- "PDF" yêu cầu chọn cách xuất báo cáo.
- true yêu cầu chọn một chế độ gửi.
- 2 có thể đại diện cho một hành động hoặc quy trình được quy ước trước.

Điểm cốt lõi không nằm ở kiểu dữ liệu của tham số. Một chuỗi, số, boolean hoặc enum đều có thể là dữ liệu điều khiển. Cần xem **ý nghĩa của giá trị và cách bên nhận sử dụng nó**.

Hãy phân biệt hai nhóm tham số:

| Nhóm tham số | Ý nghĩa | Ví dụ |
|---|---|---|
| Tham số dữ liệu | Cung cấp thông tin mà thao tác cần xử lý | `calculateTotal(items)`, trong đó `items` là danh sách mặt hàng |
| Tham số điều khiển | Chỉ định bên nhận phải chọn hành vi hoặc nhánh xử lý nào | `exportReport(report, "PDF")`, trong đó định dạng quyết định thuật toán xuất |

Một tham số có thể mang cả ý nghĩa dữ liệu lẫn điều khiển tùy ngữ cảnh. Chẳng hạn, `locale` có thể là dữ liệu nghiệp vụ cần lưu cùng hồ sơ, nhưng cũng có thể là chỉ thị chọn cách định dạng đầu ra. Vì vậy, không nên phân loại chỉ dựa vào tên hoặc kiểu tham số.

## 2. Các biểu hiện thường gặp

### Cờ boolean

Cờ boolean là dạng dễ gặp nhất:

~~~ts
function sendNotification(message: string, urgent: boolean) {
  if (urgent) {
    // Chọn kênh gửi ưu tiên và xử lý theo chính sách khẩn cấp.
  } else {
    // Dùng quy trình gửi thông thường.
  }
}

sendNotification("Máy chủ cần được kiểm tra", true);
~~~

Người đọc lời gọi khó biết `true` có ý nghĩa gì nếu không mở phần định nghĩa hàm hoặc tra tài liệu. Khi thêm các chế độ như gửi theo lịch, gửi có xác nhận hoặc gửi qua kênh dự phòng, hàm có thể xuất hiện thêm nhiều cờ. Các bên gọi phải hiểu cách kết hợp chúng.

Đổi thành đối tượng có tên trường giúp lời gọi dễ đọc hơn:

~~~ts
sendNotification(message, { urgent: true });
~~~

Cách viết này cải thiện khả năng diễn đạt ý định, nhưng bản thân nó chưa loại bỏ liên kết điều khiển. Nếu bên nhận vẫn dùng cờ để chọn nhiều nhánh triển khai mà bên gọi phải hiểu, quan hệ phụ thuộc vẫn tồn tại.

### Mã chế độ hoặc giá trị quy ước

Một hàm có thể nhận số, chuỗi hoặc enum để chọn cách xử lý:

~~~ts
type ExportFormat = "pdf" | "csv" | "json";

function exportReport(report: Report, format: ExportFormat) {
  switch (format) {
    case "pdf":
      // Xuất PDF.
      break;
    case "csv":
      // Xuất CSV.
      break;
    case "json":
      // Xuất JSON.
      break;
  }
}
~~~

Enum hoặc union type tốt hơn các số ma thuật như `1`, `2`, `3`, vì chúng làm rõ tập giá trị hợp lệ và giúp công cụ phát hiện lỗi. Tuy vậy, nếu bên gọi phải biết toàn bộ nhánh xử lý bên trong để quyết định giá trị cần truyền, đó vẫn có thể là liên kết điều khiển.

### Mã lệnh hoặc chỉ thị hành động

Một API tổng quát đôi khi nhận mã lệnh rồi thực hiện nhiều hành động:

~~~ts
type AccountAction = "lock" | "unlock" | "archive";

function updateAccount(account: Account, action: AccountAction) {
  switch (action) {
    case "lock":
      // Khóa tài khoản.
      break;
    case "unlock":
      // Mở khóa tài khoản.
      break;
    case "archive":
      // Lưu trữ tài khoản.
      break;
  }
}
~~~

Bên gọi phải biết các mã hành động mà hàm hỗ trợ. Khi thêm hành động mới, có thể phải cập nhật nhiều nơi đang tạo và truyền mã đó. Nếu mỗi hành động có quy tắc, quyền hạn hoặc vòng đời riêng, một hàm nhận mã lệnh tổng quát có thể che giấu những khác biệt quan trọng.

### Nhiều cờ phối hợp

Nhiều boolean tạo ra các tổ hợp trạng thái. Ví dụ, hai cờ `urgent` và `silent` có bốn tổ hợp; nếu chỉ một số tổ hợp hợp lệ, hàm phải tự kiểm tra và báo lỗi. Khi số cờ tăng, số tổ hợp có thể tăng nhanh, làm hợp đồng khó hiểu và khó kiểm thử.

~~~ts
sendNotification(message, {
  urgent: true,
  silent: true,
  retry: false
});
~~~

Nếu một tổ hợp không có ý nghĩa nghiệp vụ, API nên ngăn việc biểu diễn tổ hợp đó hoặc chuyển lựa chọn thành một khái niệm có tên và quy tắc rõ ràng.

## 3. Vì sao liên kết điều khiển có thể gây khó bảo trì?

Vấn đề không phải là mọi nhánh điều kiện đều xấu. Vấn đề là bên gọi phải biết quá nhiều về cách bên nhận tổ chức hành vi.

**Quyết định bị phân tán.** Nhiều bên gọi tự chọn chế độ dựa trên hiểu biết riêng. Khi chính sách thay đổi, từng nơi có thể cần cập nhật và dễ áp dụng không nhất quán.

**Chi tiết triển khai lọt qua ranh giới.** API công khai các cờ như `useFastPath`, `skipCache` hoặc `retryInternally` có thể buộc bên gọi biết những tối ưu hoặc cơ chế nội bộ. Khi cách triển khai thay đổi, hợp đồng cũng bị kéo theo.

**Ý nghĩa lời gọi không rõ ràng.** Giá trị boolean ở vị trí tham số thường không diễn đạt được ý định. Mã lệnh dạng số hoặc chuỗi tùy ý còn dễ sai chính tả hoặc truyền nhầm.

**Tổ hợp trạng thái khó kiểm soát.** Nhiều cờ độc lập có thể tạo ra tổ hợp không hợp lệ, mâu thuẫn hoặc chưa được định nghĩa.

**Kiểm thử và mở rộng tốn công.** Khi thêm chế độ, phải xem lại các nhánh, tổ hợp và các bên gọi. Nếu bên gọi còn tự quyết định chính sách, cần kiểm tra cả sự nhất quán của những quyết định đó.

**Trách nhiệm khó phân định.** Bên gọi có thể biết quá sâu về cách bên nhận xử lý; bên nhận lại phải hỗ trợ nhiều lựa chọn mà không rõ lựa chọn nào thuộc chính sách nghiệp vụ, lựa chọn nào chỉ là chi tiết kỹ thuật.

Một dấu hiệu thực tế là khi người đọc phải mở mã của hàm nhận tham số mới hiểu được ý nghĩa của một lời gọi. Đó là tín hiệu nên xem lại hợp đồng và vị trí đặt quyết định.

## 4. Ví dụ: từ cờ điều khiển đến chiến lược xử lý

Giả sử ứng dụng cần xuất báo cáo ở nhiều định dạng. Phiên bản đầu dùng một hàm nhận định dạng và tự chọn cách xuất:

~~~ts
type Report = {
  title: string;
  rows: Array<Record<string, string | number>>;
};

type ExportFormat = "pdf" | "csv";

class ReportService {
  async export(report: Report, format: ExportFormat): Promise<Uint8Array> {
    if (format === "pdf") {
      return this.exportPdf(report);
    }

    return this.exportCsv(report);
  }

  private async exportPdf(report: Report): Promise<Uint8Array> {
    // Chi tiết tạo tài liệu PDF.
    return new Uint8Array();
  }

  private async exportCsv(report: Report): Promise<Uint8Array> {
    // Chi tiết chuyển dữ liệu thành CSV.
    return new Uint8Array();
  }
}
~~~

Thiết kế này có thể chấp nhận được nếu hai định dạng là một lựa chọn nhỏ, ổn định và thuộc đúng trách nhiệm của **ReportService**. Nhưng khi mỗi định dạng cần thư viện, cấu hình, xử lý lỗi và vòng đời riêng, lớp dịch vụ vừa điều phối báo cáo vừa phải biết mọi thuật toán xuất. Bên gọi cũng phải biết các định dạng mà lớp này hỗ trợ.

Có thể đưa phần thuật toán ra sau một hợp đồng chiến lược:

~~~ts
interface ReportExporter {
  export(report: Report): Promise<Uint8Array>;
}

class PdfReportExporter implements ReportExporter {
  async export(report: Report): Promise<Uint8Array> {
    // Chi tiết tạo tài liệu PDF.
    return new Uint8Array();
  }
}

class CsvReportExporter implements ReportExporter {
  async export(report: Report): Promise<Uint8Array> {
    // Chi tiết chuyển dữ liệu thành CSV.
    return new Uint8Array();
  }
}

class ReportService {
  constructor(private readonly exporter: ReportExporter) {}

  export(report: Report): Promise<Uint8Array> {
    return this.exporter.export(report);
  }
}
~~~

Ở điểm lắp ráp ứng dụng, thành phần khởi tạo chọn triển khai phù hợp và tiêm vào dịch vụ:

~~~ts
const exporter: ReportExporter = new PdfReportExporter();
const reportService = new ReportService(exporter);

const file = await reportService.export(monthlyReport);
~~~

**ReportService** chỉ biết hợp đồng xuất báo cáo. Nó không cần kiểm tra định dạng hay biết thư viện PDF và CSV. Muốn dùng CSV, ứng dụng cung cấp **CsvReportExporter**. Có thể thay một chiến lược bằng đối tượng giả trong kiểm thử mà không sửa dịch vụ.

Trong một ứng dụng thực tế, yêu cầu định dạng có thể đến từ HTTP request. Bộ điều khiển hoặc tầng ứng dụng có thể xác thực giá trị đầu vào rồi ánh xạ nó sang chiến lược đã đăng ký. Việc ánh xạ đó thuộc ranh giới tiếp nhận yêu cầu; không nên để mọi thành phần nghiệp vụ tự phân tích chuỗi định dạng và tự tạo exporter.

Ví dụ, một bộ chọn chiến lược có thể nhận một giá trị định dạng từ yêu cầu bên ngoài:

~~~ts
class ReportExporterRegistry {
  constructor(
    private readonly exporters: Record<ExportFormat, ReportExporter>
  ) {}

  get(format: ExportFormat): ReportExporter {
    return this.exporters[format];
  }
}

const registry = new ReportExporterRegistry({
  pdf: new PdfReportExporter(),
  csv: new CsvReportExporter()
});

const selectedExporter = registry.get(requestedFormat);
const reportService = new ReportService(selectedExporter);
~~~

Trong ví dụ này, lựa chọn định dạng vẫn tồn tại vì đó là nhu cầu của người dùng. Điểm thay đổi là quyết định được xử lý tại ranh giới phù hợp, còn dịch vụ nghiệp vụ phụ thuộc vào hợp đồng chiến lược. Nếu định dạng không phải lựa chọn mà người dùng được phép quyết định, tầng tiếp nhận yêu cầu có thể tự chọn chính sách theo ngữ cảnh thay vì nhận một chỉ thị tùy ý.

## 5. Những cách thiết kế thay thế

Không có một cách thay thế duy nhất cho mọi cờ. Hãy chọn theo bản chất quyết định, số lượng hành vi và nơi sở hữu quy tắc.

### Tách thao tác khi các hành vi khác biệt rõ ràng

Nếu có hai trường hợp ổn định và dễ hiểu, hai phương thức riêng có thể biểu đạt ý định tốt hơn một boolean:

~~~ts
reportService.exportSummary(report);
reportService.exportDetailed(report);
~~~

Cách này phù hợp khi hai thao tác là hai khả năng công khai có ý nghĩa riêng. Tuy nhiên, không nên tạo hàng chục phương thức chỉ để thay thế mọi tùy chọn nhỏ. Nếu khác biệt chỉ là một cấu hình đơn giản, đối tượng tùy chọn có tên có thể dễ bảo trì hơn.

### Dùng Strategy hoặc đa hình khi thuật toán có thể thay thế

Khi nhiều thuật toán cùng thực hiện một mục tiêu qua hợp đồng chung, Strategy cho phép cung cấp thuật toán phù hợp từ bên ngoài. Bên sử dụng hợp đồng không cần biết lớp cụ thể.

Cách này hữu ích khi mỗi chiến lược có thể phát triển, kiểm thử hoặc thay thế độc lập. Nó có chi phí là thêm interface, lớp triển khai và nơi lắp ráp phụ thuộc. Nếu chỉ có một nhánh nhỏ, hiếm thay đổi, abstraction mới có thể làm mã khó theo dõi hơn lợi ích mang lại.

### Đưa chính sách vào một đối tượng có tên

Một đối tượng chính sách có thể diễn đạt một nhóm quy tắc liên quan:

~~~ts
interface RetryPolicy {
  shouldRetry(attempt: number, error: Error): boolean;
}

class BoundedRetryPolicy implements RetryPolicy {
  constructor(private readonly maxAttempts: number) {}

  shouldRetry(attempt: number, error: Error): boolean {
    return attempt < this.maxAttempts;
  }
}
~~~

Thành phần thực hiện công việc phụ thuộc vào **RetryPolicy**. Bên cấu hình có thể chọn chính sách phù hợp. Nhờ đó, logic quyết định được gom vào một nơi và có thể kiểm thử độc lập. Chính sách nên thể hiện khái niệm ổn định, có ý nghĩa; không nên tạo interface chỉ để bọc một boolean đơn giản.

### Dùng Command khi yêu cầu là một hành động độc lập

Nếu một yêu cầu có thể được xếp hàng, ghi nhận, thử lại hoặc xử lý sau, có thể biểu diễn nó bằng đối tượng lệnh:

~~~ts
type ArchiveAccountCommand = {
  accountId: string;
  requestedBy: string;
  reason: string;
};

interface CommandHandler<TCommand> {
  handle(command: TCommand): Promise<void>;
}
~~~

Command mô tả một ý định có dữ liệu và ngữ nghĩa rõ ràng. Handler chịu trách nhiệm thực hiện lệnh. Cách này hữu ích cho quy trình có vòng đời riêng, nhưng không cần thiết cho mọi lời gọi hàm thông thường. Nếu đối tượng lệnh chỉ mang một cờ như `{ enabled: true }`, việc thêm lớp trừu tượng có thể không tạo ra giá trị.

### Dùng đối tượng tùy chọn cho cấu hình đơn giản

Đối tượng tùy chọn giúp tránh nhiều tham số vị trí và đặt tên rõ ràng cho lựa chọn:

~~~ts
type RenderOptions = {
  includePageNumbers?: boolean;
  pageSize?: "A4" | "Letter";
};

renderDocument(document, {
  includePageNumbers: true,
  pageSize: "A4"
});
~~~

Đây là cách phù hợp khi các trường thực sự là cấu hình công khai và có thể kết hợp hợp lệ. Cần đặt mặc định rõ ràng, xác thực giá trị và ngăn tổ hợp mâu thuẫn. Đổi boolean vị trí thành object không tự làm biến mất control coupling; nó chỉ cải thiện biểu đạt và quản lý hợp đồng.

## 6. Xác định nơi nên đặt quyết định

Khi gặp một cờ hoặc chỉ thị, hãy tự hỏi ai có đủ thông tin và trách nhiệm để đưa ra quyết định.

- Nếu quyết định là quy tắc nghiệp vụ, đặt nó ở thành phần sở hữu quy tắc đó.
- Nếu quyết định phụ thuộc vào cấu hình ứng dụng hoặc môi trường triển khai, đặt ở tầng cấu hình hoặc điểm lắp ráp ứng dụng.
- Nếu quyết định đến từ lựa chọn hợp lệ của người dùng, xác thực ở ranh giới tiếp nhận yêu cầu rồi ánh xạ sang hành vi được hỗ trợ.
- Nếu quyết định chọn một thuật toán có thể thay thế, cân nhắc Strategy hoặc một abstraction tương đương.
- Nếu quyết định là một thao tác có vòng đời riêng, cân nhắc Command và handler.

Không phải lúc nào bên gọi cũng nên mất quyền lựa chọn. Một API thư viện có thể cần cung cấp nhiều chế độ vì đó chính là mục đích của API. Khi đó, hãy công khai các lựa chọn như một hợp đồng có chủ đích, dùng tên có nghĩa, giới hạn giá trị hợp lệ và mô tả hành vi. Tránh để bên gọi điều khiển những chi tiết mà chỉ thành phần triển khai mới nên biết.

Một chỉ thị cũng không nên thay thế việc kiểm tra quyền. Ví dụ, truyền `isAdmin: true` từ giao diện không phải bằng chứng người dùng có quyền quản trị. Thành phần thực hiện thao tác phải xác thực danh tính và quyền từ ngữ cảnh đáng tin cậy trước khi cho phép hành động.

## 7. Kiểm thử hợp đồng có cờ và chỉ thị

Kiểm thử cần xác nhận ý nghĩa công khai của từng chế độ và những giới hạn của hợp đồng.

1. **Kiểm thử từng lựa chọn hợp lệ:** xác nhận mỗi chế độ tạo ra hành vi và kết quả đã cam kết.
2. **Kiểm thử giá trị không hợp lệ:** xác nhận đầu vào lạ, thiếu hoặc không được hỗ trợ được xử lý rõ ràng.
3. **Kiểm thử tổ hợp:** nếu có nhiều tùy chọn, kiểm tra tổ hợp hợp lệ và đảm bảo tổ hợp không hợp lệ bị từ chối hoặc có quy tắc xác định.
4. **Kiểm thử mặc định:** xác nhận hành vi khi người gọi bỏ qua tùy chọn.
5. **Kiểm thử ranh giới:** xác nhận tầng tiếp nhận ánh xạ yêu cầu bên ngoài sang chiến lược hoặc chính sách đúng.
6. **Kiểm thử hợp đồng của chiến lược:** xác nhận mọi triển khai thay thế đáp ứng cùng cam kết về đầu vào, kết quả và lỗi.

Ví dụ, khi **ReportService** nhận **ReportExporter**, kiểm thử đơn vị có thể truyền một fake exporter để xác nhận dịch vụ chuyển đúng báo cáo và trả kết quả từ exporter. Kiểm thử riêng từng exporter xác nhận nội dung PDF hoặc CSV được tạo đúng. Hai loại kiểm thử bảo vệ hai phần trách nhiệm khác nhau.

Không nên khóa kiểm thử vào việc nội bộ có dùng `if`, `switch` hay một lớp cụ thể nào. Điều cần kiểm tra là hành vi mà hợp đồng công khai hứa hẹn. Nếu thay đổi cách triển khai mà hành vi vẫn đúng, các kiểm thử của bên sử dụng thường không cần thay đổi.

## 8. Quy trình xem xét một tham số điều khiển

Khi gặp một hàm nhận cờ hoặc mã chế độ, có thể xem xét theo các bước sau:

1. **Đọc ý nghĩa tham số:** nó mô tả dữ liệu cần xử lý hay ra lệnh chọn cách xử lý?
2. **Lần theo nhánh ở bên nhận:** giá trị đó điều khiển những hành vi nào, có làm lộ chi tiết nội bộ không?
3. **Tìm nơi sở hữu quyết định:** bên gọi có thật sự chịu trách nhiệm chọn hành vi đó không?
4. **Đánh giá độ ổn định:** các lựa chọn có phải một phần bền vững của hợp đồng công khai không?
5. **Kiểm tra tổ hợp:** các cờ có tạo ra trạng thái mâu thuẫn hoặc khó giải thích không?
6. **Chọn cách biểu đạt:** giữ tham số có tên, tách thao tác, dùng Strategy, chính sách hoặc Command tùy nhu cầu.
7. **Kiểm thử ranh giới:** xác nhận các lựa chọn, mặc định, lỗi và triển khai thay thế theo hợp đồng.

Bảng sau giúp đưa ra quyết định ban đầu:

| Tình huống | Hướng thiết kế nên cân nhắc |
|---|---|
| Một tùy chọn nhỏ, ổn định, có ý nghĩa với người gọi | Giữ tham số hoặc đối tượng tùy chọn có tên và tài liệu rõ ràng |
| Hai thao tác công khai khác biệt rõ và ít thay đổi | Tách thành các phương thức riêng |
| Nhiều thuật toán cùng đáp ứng một mục tiêu | Strategy hoặc đa hình qua hợp đồng |
| Quy tắc quyết định cần cấu hình và kiểm thử độc lập | Đối tượng chính sách được tiêm vào |
| Hành động cần xếp hàng, ghi nhận hoặc thử lại | Command và handler |
| Cờ điều khiển chi tiết triển khai mà người gọi không cần biết | Đưa quyết định vào bên sở hữu triển khai hoặc tầng lắp ráp phù hợp |

## Kết luận

Liên kết điều khiển xuất hiện khi bên gọi truyền cờ, mã chế độ hoặc chỉ thị để bên nhận chọn nhánh xử lý. Cách thiết kế này đôi khi phù hợp với một hợp đồng nhỏ và ổn định, nhưng trở nên khó bảo trì khi nó làm lộ chi tiết nội bộ, phân tán chính sách hoặc tạo nhiều tổ hợp trạng thái. Hãy xác định ai sở hữu quyết định, biểu đạt lựa chọn bằng hợp đồng có ý nghĩa và dùng phương thức riêng, Strategy, đối tượng chính sách, Dependency Injection hoặc Command khi chúng giải quyết đúng vấn đề. Kiểm thử ở ranh giới giúp bảo đảm các bên cộng tác theo hành vi đã cam kết khi cách triển khai thay đổi.
