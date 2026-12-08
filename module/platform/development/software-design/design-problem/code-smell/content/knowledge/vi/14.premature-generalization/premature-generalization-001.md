# Nhận diện tổng quát hóa theo dự đoán (Speculative Generality)

Một nhóm nhận yêu cầu rất cụ thể: **xuất danh sách đơn hàng thành tệp CSV**. Nhưng vì lo sau này sẽ cần PDF, Excel, gửi email và nhiều mẫu báo cáo, họ tạo trước **IReportPlugin**, **AbstractReportExporter**, registry đăng ký plugin, một tập option chung và các nhánh cho những định dạng chưa tồn tại. Sau nhiều tháng, sản phẩm vẫn chỉ xuất CSV. Muốn đổi tên một cột, lập trình viên phải đi qua nhiều lớp, cập nhật factory hoặc test các khả năng giả định chưa từng được sử dụng.

Đây có thể là **Speculative Generality (tổng quát hóa theo dự đoán)**: thiết kế một kiến trúc tổng quát vì **những tình huống tương lai chưa có nhu cầu hoặc bằng chứng đủ mạnh**, khiến phần mềm hiện tại phức tạp hơn cần thiết. Nó thường gắn với những câu như “để sau này mở rộng”, “biết đâu cần nhiều nhà cung cấp”, “phòng khi có thêm loại dữ liệu”, nhưng chưa xác định được **ai cần, khi nào cần, khác biệt thật nằm ở đâu**.

Mục tiêu của bài thuộc chương **Tổng quát hóa sớm** không phải chống lại trừu tượng, interface hay khả năng mở rộng. Mục tiêu là **nhận ra khi tính linh hoạt được thiết kế cho giả định hơn là yêu cầu đã kiểm chứng**, và biết chọn giải pháp đơn giản hiện tại mà vẫn bảo vệ những ranh giới thực sự cần thiết. Cách tiếp cận nhất quán với học phần Code Smell: sử dụng ngữ cảnh, test, lịch sử thay đổi và các phép đo làm bằng chứng thay vì refactor máy móc theo số lượng lớp.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **Speculative Generality**, phân biệt nó với trừu tượng hữu ích, với **Duplicate Code** và với một điểm mở rộng có yêu cầu thực.
2. Nhận ra các dấu hiệu: interface/abstract class không có nhu cầu độc lập, tham số chưa được dùng, nhánh tương lai, hierarchy một nhánh, plugin registry rỗng và những hook “để dành”.
3. Đánh giá chi phí **điều hướng, kiểm thử, phụ thuộc và thay đổi** của thiết kế quá tổng quát.
4. So sánh một giải pháp TypeScript phức tạp vì dự đoán với thiết kế trực tiếp cho một nhu cầu đã xác định.
5. Quyết định khi nào nên **Collapse Hierarchy**, **Inline Class/Function**, bỏ tham số, xóa code chết hoặc giữ nguyên interface/adapter có giá trị thật.
6. Đơn giản hóa có kiểm soát bằng test và kiểm tra compatibility, không làm mất hành vi, bảo mật hay các ranh giới tích hợp cần thiết.

## 2. “Tổng quát hóa” khác gì “tổng quát hóa quá sớm”?

**Tổng quát hóa (generalization)** là biểu diễn những điểm chung của nhiều tình huống bằng một hợp đồng hoặc một cơ chế có thể tái sử dụng. Nó hữu ích khi những tình huống đó **thật sự chia sẻ cùng quy tắc hoặc giao thức** và khác nhau theo những chiều đã hiểu.

**Tổng quát hóa theo dự đoán** xuất hiện khi thiết kế thêm những chiều biến thiên **chưa có căn cứ hiện tại**, ví dụ:

- Chưa có định dạng thứ hai, nhưng đã có hệ thống plugin theo định dạng.
- Chưa có nhà cung cấp thứ hai, nhưng đã có cơ chế tải class động, đăng ký và ưu tiên nhà cung cấp từ config.
- Chưa có loại chính sách bổ sung, nhưng đã tạo abstract base class với nhiều phương thức trống.
- Chưa có yêu cầu dùng nhiều nguồn dữ liệu, nhưng đã tạo repository generic cho mọi entity với hàng chục tùy chọn lọc.
- Chưa có biến thể hành vi nào, nhưng API đã có các cờ **enableAdvancedMode**, **useFutureWorkflow** và **customStrategy**.

Không thể kết luận chỉ từ việc có **một implementation**. Một interface duy nhất vẫn có thể bảo vệ ranh giới quan trọng giữa domain và hạ tầng. Điều cần hỏi là: **abstraction này phục vụ một nhu cầu, bất biến hoặc ranh giới đã biết, hay chỉ là mô hình của tương lai mà nhóm đoán trước?**

### 2.1. So sánh với thiết kế vừa đủ

| Khía cạnh | Thiết kế dựa trên nhu cầu đã biết | Tổng quát hóa theo dự đoán |
| --- | --- | --- |
| Động lực | Hợp đồng thực, khác biệt đang tồn tại, ranh giới cần bảo vệ | Dự đoán các biến thể chưa xác minh |
| API | Chỉ biểu diễn những hành vi hợp lệ và cần thiết | Nhiều option, mode, hook, interface không có caller |
| Tên | Theo khái niệm cụ thể hoặc hợp đồng ổn định | Tên rộng như **UniversalEngine**, **AbstractProcessorBase** |
| Kiểm thử | Bảo vệ các use case hiện hữu và biên hệ thống | Dành nhiều công cho trạng thái chưa có nhu cầu |
| Mở rộng | Khi nhu cầu xuất hiện, dựa vào khác biệt đã thấy | Cố đoán trước chiều thay đổi rồi khóa thiết kế vào giả định |
| Rủi ro | Có thể cần refactor khi biến thể thật đến | Mang chi phí phức tạp ngay lập tức, đôi khi còn khó thích nghi về sau |

Sự khác biệt không phải số lớp, mà là **mối quan hệ giữa cấu trúc hiện tại và vấn đề thực sự cần giải quyết**.

### 2.2. YAGNI không đồng nghĩa không thiết kế

**YAGNI — You Aren't Gonna Need It** nhắc rằng không nên cài đặt khả năng khi chưa có nhu cầu. Nhưng YAGNI **không có nghĩa** bỏ qua thiết kế rõ trách nhiệm, khả năng kiểm thử, an toàn dữ liệu, transaction, giới hạn dependency hoặc hợp đồng bên ngoài. Một hàm cụ thể vẫn có thể có tên đúng, đầu vào có kiểm tra và test tốt.

**Thiết kế vừa đủ** là thiết kế đáp ứng yêu cầu hiện tại và không gây trở ngại vô lý cho thay đổi đã có căn cứ. Không cần chứng minh hệ thống sẽ không bao giờ mở rộng; chỉ cần không trả chi phí cho những khả năng chưa cần thiết.

## 3. Dấu hiệu nhận diện Speculative Generality

### 3.1. Interface hoặc abstract class chỉ có một implementation vì một tương lai không rõ

~~~ts
interface UserNameFormatterStrategy {
  format(firstName: string, lastName: string): string;
}

class DefaultUserNameFormatter implements UserNameFormatterStrategy {
  format(firstName: string, lastName: string): string {
    return firstName + " " + lastName;
  }
}

class UserNameFormatterStrategyFactory {
  create(): UserNameFormatterStrategy {
    return new DefaultUserNameFormatter();
  }
}
~~~

Nếu sản phẩm chỉ cần ghép tên, không có locale, không có biến thể định dạng hoặc boundary kỹ thuật nào, **strategy + factory** có thể chưa đem lại lợi ích so với một hàm được đặt tên rõ. Nhưng nếu nhiều locale hoặc quy tắc tên người dùng thật sự đã tồn tại, cấu trúc có thể hoàn toàn hợp lý.

### 3.2. Tham số, option và hook không có người sử dụng

~~~ts
type ExportOptions = {
  format: "csv" | "pdf" | "xlsx";
  pageSize?: "A4" | "Letter";
  templateName?: string;
  password?: string;
  onBeforeRender?: () => void;
};
~~~

Nếu hệ thống chỉ xuất CSV, các field dành cho PDF, template và bảo vệ tệp chưa có hành vi thực tế. Caller phải đoán tổ hợp nào được chấp nhận và những option nào bị bỏ qua. **Một option được khai báo nhưng chưa được dùng không tự chứng minh smell**; nó là tín hiệu để kiểm tra hợp đồng, kế hoạch phát hành và consumer thật.

### 3.3. Hệ phân cấp một nhánh và override rỗng

Khi **AbstractOrderProcessor → StandardOrderProcessor** là con duy nhất, lớp base có nhiều phương thức **protected**, nhưng lớp con chỉ gọi **super** hoặc trả về giá trị mặc định, cần hỏi base class đang làm rõ một giao thức gì. Nếu không, hệ phân cấp có thể tồn tại chỉ vì “sau này có nhiều processor”.

Nếu framework bắt buộc một lớp con hoặc có extension point công khai được dùng bởi bên thứ ba, lại là câu chuyện khác. Phải kiểm tra hợp đồng runtime và người dùng trước khi gộp.

### 3.4. Registry và factory quản lý một khả năng duy nhất

Registry có **register()**, **resolve()**, cơ chế ưu tiên plugin và dynamic loading, nhưng chỉ có một mục được đăng ký tĩnh trong startup. Nếu không có khả năng thêm plugin lúc chạy hoặc nhu cầu thay implementation, thêm lớp registry có thể chỉ tăng đường đi từ yêu cầu đến hành vi.

### 3.5. Code không thể chạy hoặc nhánh không bao giờ được chọn

~~~ts
function renderReport(format: "csv" | "pdf"): string {
  if (format === "pdf") {
    throw new Error("PDF_NOT_SUPPORTED_YET");
  }
  return "order_id,total_cents";
}
~~~

Nhánh chưa hỗ trợ có thể cần thiết khi hợp đồng API **đã được ký kết** và phải trả lỗi rõ cho một giá trị hợp lệ trong schema. Nhưng nếu **PDF chưa phải giá trị được chấp nhận**, việc thêm nó vào kiểu khiến caller tin rằng API hỗ trợ một khả năng không tồn tại.

### 3.6. Chuỗi lớp chuyển tiếp dài hơn hành vi thực

Một yêu cầu gọi **Controller → ExportFacade → ExportManager → ExportFactory → CsvPlugin → CSV formatter** trong khi các lớp giữa chỉ chuyển tham số. Nếu mỗi tầng không che một trách nhiệm hoặc hợp đồng quan trọng, luồng đọc hiểu có thể bị phân mảnh. Không nên xóa tầng API, authorization hoặc adapter chỉ vì sơ đồ có nhiều ô; cần phân biệt **độ sâu hợp lý** và **độ sâu do giả định mở rộng**.

## 4. Ví dụ xuyên suốt: tính năng xuất báo cáo CSV

### 4.1. Yêu cầu thực tế trong ví dụ

Giả sử sản phẩm đã thống nhất một yêu cầu:

1. Cho phép xuất các dòng đơn hàng có **orderId** và **totalCents** thành CSV.
2. Cột theo thứ tự **order_id,total_cents**.
3. **orderId** trong miền ví dụ là ID hệ thống theo dạng **ORD-** cộng sáu chữ số hoặc chữ cái in hoa; **totalCents** là số nguyên an toàn không âm.
4. Tệp dùng ký tự UTF-8, dòng kết thúc bằng **CRLF**; cách lưu tệp và đặt tên file thuộc tầng giao tiếp.
5. Chưa có yêu cầu PDF, XLSX, plugin do khách hàng tự đăng ký hoặc mã hóa tệp.

Các quy tắc là **giả định cho ví dụ**, không phải định dạng xuất báo cáo áp dụng cho mọi sản phẩm. Đầu vào sẽ được kiểm tra trước khi tạo CSV; việc dùng ID có ký tự giới hạn cũng loại bỏ nhu cầu escape ký tự phân cách trong chính trường ID ở ví dụ này. Với dữ liệu văn bản tự do, CSV phải escape dấu phẩy, dấu nháy và xuống dòng; khi mở trong spreadsheet cần cân nhắc cả công thức do dữ liệu không tin cậy gây ra.

### 4.2. Phiên bản tổng quát hóa sớm

Nhóm thiết kế tất cả điểm mở rộng dự đoán trước:

~~~ts
type OrderReportRow = Readonly<{
  orderId: string;
  totalCents: number;
}>;

type ReportFormat = "csv" | "pdf" | "xlsx";

type ReportOptions = Readonly<{
  format: ReportFormat;
  pageSize?: "A4" | "Letter";
  templateName?: string;
  encryptionPassword?: string;
}>;

interface ReportPlugin {
  readonly format: ReportFormat;
  render(
    rows: readonly OrderReportRow[],
    options: ReportOptions
  ): string | Uint8Array;
}

class CsvReportPlugin implements ReportPlugin {
  readonly format = "csv" as const;

  render(rows: readonly OrderReportRow[]): string {
    const lines = ["order_id,total_cents"];
    for (const row of rows) {
      if (
        !/^ORD-[A-Z0-9]{6}$/.test(row.orderId) ||
        !Number.isSafeInteger(row.totalCents) ||
        row.totalCents < 0
      ) {
        throw new Error("INVALID_REPORT_ROW");
      }
      lines.push(row.orderId + "," + String(row.totalCents));
    }
    return lines.join("\r\n");
  }
}

class ReportRegistry {
  private readonly plugins = new Map<ReportFormat, ReportPlugin>();

  register(plugin: ReportPlugin): void {
    this.plugins.set(plugin.format, plugin);
  }

  render(
    rows: readonly OrderReportRow[],
    options: ReportOptions
  ): string | Uint8Array {
    const plugin = this.plugins.get(options.format);
    if (!plugin) throw new Error("UNSUPPORTED_REPORT_FORMAT");
    return plugin.render(rows, options);
  }
}

const reportRegistry = new ReportRegistry();
reportRegistry.register(new CsvReportPlugin());

function exportOrders(
  rows: readonly OrderReportRow[],
  options: ReportOptions
): string | Uint8Array {
  return reportRegistry.render(rows, options);
}
~~~

Đoạn code có thể chạy với CSV, nhưng chứa nhiều **giả định tương lai**:

| Thành phần | Giá trị hiện tại | Phần được trả giá trước cho tương lai |
| --- | --- | --- |
| **ReportFormat** | Chỉ dùng **csv** | **pdf**, **xlsx** có thể được xem là giá trị hợp lệ dù chưa triển khai |
| **ReportOptions** | Chỉ cần chọn định dạng CSV | **pageSize**, **templateName**, **encryptionPassword** không có ngữ nghĩa trong CSV |
| **ReportPlugin** | Một implementation duy nhất | Hợp đồng cho nhiều plugin, kể cả sự khác biệt trả **string/Uint8Array** |
| **ReportRegistry** | Đăng ký tĩnh một plugin | Cơ chế đăng ký và lookup không giải quyết nhu cầu có thật |
| **exportOrders** | Chuyển tiếp tham số | Caller phải biết registry và kiểu kết quả rộng |

Phần **render()** của **CsvReportPlugin** không cần dùng **ReportOptions**; TypeScript cho phép một method nhận ít tham số hơn khi triển khai interface ở ví dụ này, nhưng sự khác biệt cũng cho thấy option không thuộc trách nhiệm của CSV. Nếu ứng dụng có quy định lint hoặc chuẩn giao diện nghiêm hơn, có thể viết tham số không dùng với dấu gạch dưới; điều đó **không biến một option chưa cần thành trách nhiệm có ích**.

**ReportRegistry** cũng có thể cho phép thay plugin hiện hữu bằng cách đăng ký lại cùng format, nhưng ở ví dụ này không có yêu cầu hot-swap. Việc lựa chọn cách thay thế plugin, xung đột đăng ký hoặc thứ tự khởi tạo trở thành các câu hỏi kỹ thuật do kiến trúc tự tạo ra.

### 4.3. Đường đi của một lời gọi đơn giản

~~~mermaid
flowchart LR
    A["Export orders"] --> B["exportOrders"]
    B --> C["ReportRegistry"]
    C --> D["CsvReportPlugin"]
    D --> E["CSV text"]
    C -. "PDF/XLSX giả định" .-> F["Chưa có plugin"]
~~~

Mỗi bước đều có thể được giải thích về mặt OOP, nhưng người bảo trì muốn đổi tên cột **total_cents** phải tìm được lớp thực sự sở hữu định dạng. Nếu registry và plugin không mang một hợp đồng cần thiết, những tầng đó làm tăng đường đi mà không cải thiện trải nghiệm hiện tại.

## 5. Phiên bản vừa đủ cho yêu cầu hiện tại

Một giải pháp trực tiếp có thể là một hàm xuất CSV với đầu vào và kết quả rõ:

~~~ts
type OrderReportRow = Readonly<{
  orderId: string;
  totalCents: number;
}>;

function exportOrdersCsv(
  rows: readonly OrderReportRow[]
): string {
  const lines = ["order_id,total_cents"];

  for (const row of rows) {
    if (
      !/^ORD-[A-Z0-9]{6}$/.test(row.orderId) ||
      !Number.isSafeInteger(row.totalCents) ||
      row.totalCents < 0
    ) {
      throw new Error("INVALID_REPORT_ROW");
    }
    lines.push(row.orderId + "," + String(row.totalCents));
  }

  return lines.join("\r\n");
}

const csv = exportOrdersCsv([
  { orderId: "ORD-A1B2C3", totalCents: 12_500 },
  { orderId: "ORD-D4E5F6", totalCents: 0 }
]);
~~~

Ở phiên bản này:

- **Tên hàm** cho biết chính xác định dạng và loại dữ liệu.
- **Chữ ký** trả **string**, không bắt consumer xử lý **string hoặc Uint8Array** khi chỉ có CSV.
- **Không có giá trị format giả**, option PDF/XLSX chưa hỗ trợ hoặc registry không có nhu cầu.
- **Quy tắc dữ liệu đầu vào** vẫn được kiểm tra; đơn giản hóa không phải bỏ validation.
- Khi có yêu cầu định dạng mới, nhóm có thể xem sự khác biệt **thật** rồi quyết định có cần abstraction chung không.

Một lưu ý: các định nghĩa **OrderReportRow** và hàm cùng ý nghĩa ở phần 4, 5 là **hai phiên bản độc lập để so sánh**, không nên dán cùng lúc hai type alias có tên giống nhau vào một file. Phần **render()** của phiên bản plugin cũng sử dụng cùng quy tắc CSV để phép so sánh tập trung vào cấu trúc, không phải thay đổi kết quả nghiệp vụ.

### 5.1. “Đơn giản” không có nghĩa thiếu kiểm tra an toàn

Hàm trên chỉ nhận **ID theo định dạng chặt** và số tiền xu không âm. Với báo cáo thực tế có tên khách hàng, ghi chú hoặc dữ liệu từ người dùng, cần escape CSV đúng chuẩn và đánh giá nguy cơ **CSV formula injection** khi file được mở bằng ứng dụng bảng tính. Không nên sao chép đoạn nối chuỗi ở trên cho dữ liệu tùy ý.

Việc viết CSV dưới dạng string có thể chưa phù hợp với báo cáo hàng triệu dòng; nếu yêu cầu về streaming, bộ nhớ và giới hạn kích thước **đang tồn tại**, cần thiết kế theo yêu cầu đó. Không nên bỏ qua nhu cầu đã được chứng minh chỉ vì muốn áp dụng YAGNI.

### 5.2. Khi PDF thực sự được yêu cầu

Lúc cần xuất PDF, hai định dạng có thể khác nhau ở nhiều mặt: cấu trúc trang, font, mã hóa bytes, streaming, metadata, xử lý lỗi và cách đặt tên file. Nhóm khi đó có dữ liệu để chọn:

1. Hai hàm riêng **exportOrdersCsv** và **exportOrdersPdf**, nếu khác biệt lớn và số consumer nhỏ.
2. Một use case **ExportOrderReport** điều phối hai adapter theo **định dạng thực sự hỗ trợ**.
3. Interface/strategy chung, nếu nhiều định dạng có hợp đồng kết quả đủ ổn định để gộp mà không cần hàng loạt cờ.

Không bắt buộc quay lại đúng mô hình registry ở phần 4. **Thêm biến thể thật không chứng minh thiết kế đoán trước ban đầu là tối ưu**; đôi khi khác biệt thực tế khiến abstraction đó không phù hợp.

## 6. Vì sao thiết kế dự đoán có thể cản trở tương lai?

Nghe có vẻ nghịch lý: mục tiêu là dễ mở rộng, nhưng thực tế tổng quát hóa sớm có thể làm mở rộng **khó hơn**. Nguyên nhân là cấu trúc đã khóa vào một mô hình biến thiên chưa được kiểm chứng.

### 6.1. Đoán sai chiều thay đổi

Nhóm nghĩ sẽ thay **định dạng tệp**, nên tạo **ReportPlugin** theo format. Nhưng nhu cầu thực tế về sau có thể là:

- CSV cần chạy trên dữ liệu lớn theo kiểu streaming.
- Một số loại báo cáo cần phân quyền từng cột.
- Khách hàng muốn xuất theo thời gian và nhận link tải sau khi job hoàn tất.
- Tệp cần được mã hóa và lưu trong kho tạm thay vì trả trực tiếp.

Những thay đổi này là về **khối lượng, quyền, quy trình xử lý hoặc hạ tầng**, không chỉ về format. Interface **render(rows): string | Uint8Array** bắt buộc tạo toàn bộ kết quả trong bộ nhớ có thể trở thành trở ngại cho streaming. Khi đó nhóm phải thay chính abstraction đã tạo để “phòng tương lai”.

### 6.2. Mọi caller phải chấp nhận một hợp đồng quá rộng

Một API nhận **ReportOptions** có nhiều field tùy chọn khiến caller phải biết **những tổ hợp nào được hỗ trợ**, những field nào bị bỏ qua và lỗi nào có thể xảy ra. Khi chỉ xuất CSV, đa số tổ hợp không mang ý nghĩa. Càng nhiều state không hợp lệ được biểu diễn, càng cần kiểm tra và ghi tài liệu để tránh sử dụng sai.

### 6.3. Thêm tầng làm tăng chi phí đọc hiểu

Một yêu cầu sửa nhỏ có thể phải đi qua factory, registry, abstract class và implementation. Số file/số bước điều hướng tăng không tự động gây lỗi, nhưng đó là chi phí thật nếu mỗi tầng không tạo một hợp đồng hay giảm coupling. **Abstraction có ích phải tiết kiệm nhận thức hoặc chi phí thay đổi so với việc không có nó**.

### 6.4. Phần không được dùng vẫn có chi phí

Code chưa dùng có thể vẫn cần:

- Kiểm thử type/check và cập nhật khi library nâng phiên bản.
- Đọc và đánh giá bảo mật, dependency và cách xử lý lỗi.
- Tài liệu về option, mode và extension point.
- Bảo vệ tính tương thích nếu API đã lộ ra ngoài.
- Review khi chỉnh sửa cấu trúc chung.

**Chi phí không đồng nghĩa cứ thấy code không dùng là phải xóa**. Đôi khi một capability là hợp đồng tương lai đã được công bố. Nhưng phần không có consumer và không có lý do kỹ thuật rõ là ứng viên đáng điều tra.

## 7. Những ví dụ khác thường gặp

### 7.1. Repository generic cho mọi entity

~~~ts
interface GenericRepository<T, TId, TFilter> {
  findById(id: TId): Promise<T | null>;
  findAll(filter?: TFilter): Promise<T[]>;
  save(item: T): Promise<void>;
  delete(id: TId): Promise<void>;
  upsert(item: T): Promise<void>;
}
~~~

Nếu hiện chỉ có một luồng đọc Order theo ID, một hợp đồng **OrderReader.findById()** có thể phù hợp hơn. **GenericRepository** có thể ép các entity không cho phép xóa, không có tìm kiếm tùy ý hoặc yêu cầu transaction riêng phải cài đặt những method không có nghĩa.

Tuy nhiên, một cơ sở hạ tầng persistence có nhiều entity và CRUD thực sự thống nhất có thể hưởng lợi từ interface tổng quát. Cần phân biệt **API kỹ thuật của hạ tầng** với **hợp đồng nghiệp vụ**.

### 7.2. Cấu hình “để sau này” trong domain

~~~ts
type PricingOptions = {
  useExperimentalTaxEngine?: boolean;
  futureDiscountStrategy?: string;
  allowAlternativeRounding?: boolean;
};
~~~

Nếu ba lựa chọn chưa được phép trong sản phẩm, việc đưa chúng vào chữ ký có thể làm người gọi hiểu nhầm rằng các chế độ đều hợp lệ. Khi yêu cầu thật xuất hiện, nhóm có thể tạo một **PricingPolicy** mang tên theo quy tắc, thay vì bắt caller truyền các cờ khó kiểm soát.

### 7.3. Plugin framework trong ứng dụng đóng

Một module tự đăng ký handler bằng string key và nạp dynamic module, nhưng mọi plugin đều được đóng gói cùng ứng dụng, không có cấu hình thay thế và không có consumer bên ngoài. Nếu chỉ để tránh lệnh gọi trực tiếp, cơ chế plugin có thể là overengineering.

Ngược lại, hệ thống có **plugin thật do bên thứ ba phát triển**, cần kiểm soát quyền, version và sandbox, thì registry/plugin interface là khả năng cốt lõi chứ không phải tổng quát hóa sớm.

### 7.4. Event bus chỉ để gọi một handler đồng bộ

Nếu **placeOrder()** đăng một event nội bộ rồi handler duy nhất lại gọi ngay một hàm cùng process, mà không có nhu cầu tách transaction, audit hoặc bất đồng bộ, đường đi có thể khó quan sát hơn một lời gọi trực tiếp. Nhưng event có thể cần thiết nếu nhiều consumer độc lập, ranh giới eventual consistency hoặc retry thực sự tồn tại. Không được thay event bằng lời gọi trực tiếp mà không kiểm chứng **thứ tự, lỗi và độ tin cậy**.

## 8. Cần phân biệt với các code smell gần nhau

| Khái niệm | Điểm trọng tâm | Cách phân biệt |
| --- | --- | --- |
| **Speculative Generality** | Xây khả năng cho những biến thể chưa có bằng chứng | “Khả năng này phục vụ yêu cầu đã tồn tại hay một tương lai phỏng đoán?” |
| **Duplicate Code** | Cùng đoạn hoặc tri thức có nhiều nơi biểu diễn | “Các bản sao có thực sự cùng lý do thay đổi không?” |
| **Premature DRY / Wrong Abstraction** | Gộp các trường hợp hiện có nhưng **không cùng ngữ nghĩa** | “Các caller đã tồn tại bị buộc chia sẻ một abstraction sai không?” |
| **Middle Man / Lazy Class** | Một lớp ít mang trách nhiệm, chủ yếu chuyển lời gọi | “Xóa nó có làm mất hợp đồng, bất biến hay ranh giới gì không?” |
| **Large Class** | Một lớp có nhiều trách nhiệm hoặc lý do thay đổi | “Các quyết định nào đã bị gom vào một nơi không gắn kết?” |
| **Long Method** | Hàm quá dài hoặc phức tạp đối với mục đích của nó | “Có các bước độc lập đáng tách, hay việc tách sẽ làm luồng bị phân mảnh?” |

**Sai lầm thường gặp:** thấy interface có một implementation rồi kết luận ngay **Speculative Generality**. Có interface là chuyện cấu trúc; để xác định smell cần xem **mục đích, hợp đồng, consumer và rủi ro đã biết**. Tương tự, hai class có tên giống nhau có thể gây Duplicate Code nhưng chưa có nghĩa đó là tổng quát hóa quá sớm.

### 8.1. Mối quan hệ nhân quả chỉ là giả thuyết

Tổng quát hóa quá sớm **có thể** dẫn tới **Large Class** khi một engine hỗ trợ quá nhiều mode, **Long Method** khi logic chọn nhánh ngày càng dài, **Feature Envy** khi generic helper đọc sâu các object cụ thể, **Shotgun Surgery** khi đổi một nhu cầu phải chỉnh interface/registry/factory/implementation cùng lúc. Nhưng không thể kết luận tất cả tình huống đều xảy ra; phải xác minh bằng code và thay đổi thực tế.

## 9. Khi nào một điểm mở rộng có căn cứ để giữ lại?

Một abstraction nhỏ vẫn có thể cần thiết ngay từ đầu. Các trường hợp thường có lý do:

### 9.1. Ranh giới domain – hạ tầng

~~~ts
type CaptureRequest = Readonly<{
  orderId: string;
  amountCents: number;
}>;

type CaptureResult = Readonly<{
  providerReference: string;
}>;

interface PaymentGateway {
  capture(request: CaptureRequest): Promise<CaptureResult>;
}

class CheckoutService {
  constructor(private readonly gateway: PaymentGateway) {}

  async capturePayment(request: CaptureRequest): Promise<CaptureResult> {
    return this.gateway.capture(request);
  }
}
~~~

Ngay cả khi chỉ có **một nhà cung cấp thanh toán**, interface **PaymentGateway** có thể hữu ích vì bảo vệ domain/application khỏi SDK, protocol, lỗi và test tích hợp. Nó phục vụ một **ranh giới kỹ thuật hiện hữu**, không nhất thiết là giả định “sau này sẽ có mười nhà cung cấp”.

Lưu ý: interface **không tự xử lý idempotency, bảo mật hoặc giao dịch phân tán**; các yêu cầu đó phải được thiết kế trong luồng thanh toán riêng. Không tạo interface chỉ vì test double có thể dễ viết hơn: cũng cần xem dependency thực tế và phương án test phù hợp.

### 9.2. Yêu cầu nhiều tenant, locale hoặc giao thức đã được chốt

Nếu sản phẩm đã hỗ trợ tiếng Việt và tiếng Anh với quy tắc hiển thị khác nhau, một chiến lược locale là nhu cầu thật. Nếu roadmap đã có cam kết hợp đồng và integration với API thứ hai cần phát hành cùng phiên bản, việc chuẩn bị boundary có thể hợp lý dù implementation thứ hai chưa triển khai xong. **Mức độ bằng chứng và thời điểm sử dụng** quan trọng hơn việc biến thể đã có trong production hay chưa.

### 9.3. Ràng buộc an toàn, pháp lý và vận hành có thể đòi chuẩn bị

Một interface hoặc adapter duy nhất vẫn hữu ích nếu giúp kiểm soát bí mật, quyền truy cập, audit, transaction, retry, timeout hay phục hồi thất bại. Những trách nhiệm đó là nhu cầu hiện tại. Không nên xóa boundary quan trọng chỉ để đạt số lượng class thấp hơn.

### 9.4. Framework công khai thật sự là sản phẩm

Nếu sản phẩm của nhóm **chính là SDK/plugin platform**, extension point là yêu cầu chính. Tính mở rộng có consumer đã biết hoặc hợp đồng công khai, cần versioning và test compatibility. Đó không phải tình huống giống ứng dụng chỉ xuất CSV nội bộ.

## 10. Thu thập bằng chứng trước khi kết luận

Hãy khảo sát abstraction đáng ngờ với các câu hỏi sau:

1. **Ai thực sự đang dùng?** Có consumer runtime, public API, test hợp đồng hoặc plugin ngoài không?
2. **Yêu cầu nguồn gốc là gì?** Đã được phê duyệt, có thời điểm phát hành, hoặc chỉ là ý tưởng ở buổi họp?
3. **Biến thể nào tồn tại hôm nay?** Chúng khác nhau về hành vi, dữ liệu, trách nhiệm hay chỉ là cách đặt tên?
4. **Điều gì sẽ mất nếu bỏ?** Ranh giới dependency, bất biến, quyền truy cập, transaction, retry, protocol hoặc contract?
5. **Lịch sử thay đổi nói gì?** Cờ/hook có được dùng hay chỉ thêm vì “phòng khi cần”? Một thay đổi nhỏ có phải chạm nhiều tầng không?
6. **Khả năng mở rộng thực sự nằm ở đâu?** Một nhà cung cấp mới, định dạng mới, streaming, hay quyền truy cập? Cấu trúc hiện tại có phù hợp chiều thay đổi đã xuất hiện không?
7. **Rủi ro migration là gì?** Consumer ngoài có đang phụ thuộc schema, interface hoặc cấu hình cũ không?
8. **Lợi ích giản lược có lớn hơn chi phí không?** Có cần chạm vùng mã ổn định, thiếu test hoặc nhiều tích hợp rủi ro không?

### 10.1. Những chỉ số nên dùng như tín hiệu

| Tín hiệu | Giúp trả lời | Giới hạn |
| --- | --- | --- |
| Số implementation thực của interface | Có chiều biến thiên đã tồn tại không? | Một implementation vẫn có thể tạo boundary hữu ích |
| Số method hoặc option không có caller | Có chức năng “để dành” không? | Có thể là API công khai được consumer ngoài sử dụng |
| Độ sâu đường gọi và số lớp chuyển tiếp | Công điều hướng tới hành vi chính có lớn không? | Mỗi tầng có thể bảo vệ một trách nhiệm thực |
| Số nhánh theo mode/strategy | API tổng quát có state không hợp lệ không? | Một dispatcher thật có thể cần nhiều nhánh |
| Lịch sử commit thêm hook/cờ | Nhu cầu phát sinh từ yêu cầu nào? | Commit không luôn ghi rõ bối cảnh |
| Các file thường cùng đổi | Thay đổi nhỏ có lan qua nhiều lớp do cấu trúc không? | Sửa nhiều nơi có thể là hợp lý với giao thức ngoài |
| Thời gian review và lỗi hồi quy | Abstraction có làm sửa đổi tốn công hơn? | Ảnh hưởng bởi kinh nghiệm và độ khó yêu cầu |
| Nỗ lực test và vận hành | Có phải duy trì trạng thái/nhánh chưa được dùng không? | Test dự phòng có thể là trách nhiệm hợp đồng chính đáng |

**Không có ngưỡng phổ quát** như “một interface có một implementation thì xóa”, “trên ba lớp là overengineering” hoặc “chưa có caller là code chết”. Các số đo cần đặt bên cạnh hợp đồng, lịch sử và lý do thiết kế.

## 11. Quy trình giảm tổng quát hóa thừa mà không làm đổi hành vi

### Bước 1. Chọn một tác vụ bảo trì cụ thể

Ví dụ: “Đổi tên cột CSV” hoặc “Thêm kiểm tra tổng tiền xu hợp lệ”. Ghi lại đường đi từ use case tới nơi xử lý thật và các phần đang không giúp giải quyết tác vụ.

### Bước 2. Xác minh hợp đồng và người dùng

Tìm nơi đăng ký plugin, reflection/dynamic load, dependency injection, cấu hình, API public và các consumer ngoài. Một implementation duy nhất trong repo không đảm bảo **không có người dùng qua extension point công khai**.

### Bước 3. Viết test đặc trưng cho hành vi đang được chấp nhận

Ghi lại kết quả, lỗi, side effect và thứ tự gọi. Nếu code chưa có test, tạo characterization test qua API đang dùng, không chỉ test nội bộ registry. Với CSV, test nội dung cột, thứ tự, CRLF, dữ liệu rỗng và dòng không hợp lệ.

### Bước 4. Xác định phần cần giữ, phần chỉ phục vụ giả định

Giữ validation tiền, quyền truy cập, giới hạn dữ liệu và giao diện API đã cam kết. Xem xét bỏ **ReportRegistry**, **ReportOptions** chưa dùng và các format không hỗ trợ nếu chúng không phải hợp đồng ngoài.

### Bước 5. Refactor từng bước

- **Inline Class/Inline Function** cho tầng chuyển tiếp không có trách nhiệm.
- **Collapse Hierarchy** nếu hệ phân cấp một nhánh chỉ tồn tại vì tương lai dự đoán.
- **Remove Parameter** khi tham số không dùng và không thuộc hợp đồng công khai bắt buộc.
- **Remove Dead Code** cho nhánh/hook thật sự không có consumer.
- **Rename Method** thành **exportOrdersCsv** nếu tên cụ thể diễn đạt đúng hành vi.
- **Giữ adapter/port** nếu nó tách dependency hạ tầng đang tồn tại.

Không áp dụng tất cả kỹ thuật theo checklist. Chọn thay đổi **nhỏ nhất đủ cải thiện ranh giới**, tránh một PR xóa nửa kiến trúc và đồng thời đổi chính sách nghiệp vụ.

### Bước 6. Chuyển caller và xử lý compatibility

Nếu **exportOrders(rows, {format: "csv"})** là API public, thay trực tiếp bằng **exportOrdersCsv(rows)** có thể phá client. Có thể giữ một facade chuyển tiếp tạm thời cho phiên bản cũ, thông báo deprecation và chuyển từng consumer. Bỏ code chỉ khi có bằng chứng không còn cần hoặc đã thực hiện kế hoạch versioning.

### Bước 7. Đọc diff, test và đo lại

Chạy type-check, unit test, integration/contract test phù hợp. Đo tác vụ ở bước 1: giờ có ít nơi phải hiểu hơn không? Ranh giới quan trọng còn nguyên không? Các lỗi và trường hợp dữ liệu biên có được giữ nguyên không? Nếu simplification làm tăng coupling với hạ tầng hoặc bỏ kiểm tra an toàn, cần xem lại.

## 12. Ví dụ test kiểm chứng chức năng CSV trước/sau

Với hàm **exportOrdersCsv** của phiên bản đơn giản, test minh họa:

~~~ts
import assert from "node:assert/strict";

assert.equal(
  exportOrdersCsv([
    { orderId: "ORD-A1B2C3", totalCents: 12_500 },
    { orderId: "ORD-D4E5F6", totalCents: 0 }
  ]),
  "order_id,total_cents\r\n" +
  "ORD-A1B2C3,12500\r\n" +
  "ORD-D4E5F6,0"
);

assert.equal(exportOrdersCsv([]), "order_id,total_cents");

assert.throws(
  () => exportOrdersCsv([
    { orderId: "INVALID", totalCents: 1_000 }
  ]),
  /INVALID_REPORT_ROW/
);

assert.throws(
  () => exportOrdersCsv([
    { orderId: "ORD-A1B2C3", totalCents: -10 }
  ]),
  /INVALID_REPORT_ROW/
);
~~~

Test này bảo vệ một số hành vi quan sát được, không phải chứng minh tính tương thích toàn hệ thống. Với một ứng dụng thật, cần kiểm tra encoding khi tải xuống, tiêu đề HTTP, UTF-8 BOM nếu hợp đồng yêu cầu, tên file, quyền xuất dữ liệu, xử lý dữ liệu cá nhân và lỗi hạ tầng.

**Lưu ý quan trọng:** không nên chỉnh thuật toán CSV hoặc thay quy định định dạng báo cáo cùng lúc chỉ vì bỏ registry. Nếu quá trình simplification cần chuyển từ string sang stream để hỗ trợ tệp lớn, đó là **thay đổi hợp đồng và cách thực thi riêng**, phải được mô tả và kiểm chứng cụ thể.

## 13. Liên hệ với các code smell khác và hướng xử lý

| Code smell | Tổng quát hóa theo dự đoán có thể tạo hoặc che giấu gì? | Kiểm chứng trước khi xử lý |
| --- | --- | --- |
| **Long Method** | Dispatcher “generic” có nhiều nhánh cho format/strategy giả định | Những nhánh nào là nhu cầu thật, những nhánh nào chưa bao giờ được gọi? |
| **Large Class** | **UniversalProcessor** tích lũy option và phương thức phục vụ nhiều tương lai tưởng tượng | Lớp có những lý do thay đổi nào hiện thực sự tồn tại? |
| **Duplicate Code** | Cố tạo framework chung trước khi có nhiều trường hợp, hoặc sao chép cùng quy tắc để tránh framework | Các bản sao thuộc cùng tri thức hay chỉ giống cú pháp? |
| **Feature Envy** | Helper generic cần đọc sâu dữ liệu của nhiều domain để quyết định từng ngoại lệ | Hành vi thực thuộc về đối tượng/policy nào? |
| **Shotgun Surgery** | Sửa một trường hợp phải cập nhật interface, base class, registry, factory, cấu hình và implementation | Có tầng nào chỉ chuyển tiếp, hay nhiều file sửa là do hợp đồng ngoài hợp lệ? |

**Ví dụ:** nếu đổi tên cột CSV phải sửa interface **ReportPlugin**, một registry không dùng tới, ba loại option dự phòng và formatter, đó là tín hiệu cấu trúc lan truyền thay đổi. Tuy nhiên, sửa cả test, API serializer và tài liệu cùng lúc **không tự động** là Shotgun Surgery; có những cập nhật đi kèm là trách nhiệm bình thường của một thay đổi giao thức.

### 13.1. Kết hợp với DRY đúng thời điểm

Tổng quát hóa sớm khác việc **gộp sai các quy tắc đã tồn tại**. Với Speculative Generality, nhiều biến thể chưa hề được triển khai; với một **wrong abstraction do DRY quá sớm**, nhiều đoạn mã có thật bị gộp vì giống hình thức nhưng khác ý nghĩa. Hai lỗi có thể cùng xuất hiện: một framework được tạo cho các trường hợp giả định, rồi ép mọi trường hợp thật vào framework đó.

Hướng xử lý chung vẫn là **tìm đúng tri thức và chủ sở hữu quyết định**, nhưng hành động cụ thể khác nhau. Có lúc nên xóa hook, có lúc nên tách các chính sách, có lúc giữ adapter vì ranh giới đã có giá trị.

## 14. Những hiểu lầm cần tránh

**“Một interface chỉ có một implementation là smell.”** Không nhất thiết. Nó có thể là port cho cổng thanh toán hoặc boundary bảo mật quan trọng. Xét mục đích và consumer trước khi xóa.

**“YAGNI có nghĩa không cần test và validation.”** Sai. Yêu cầu hiện tại vẫn cần được thực hiện đúng, an toàn và có khả năng bảo trì. Không viết khả năng chưa cần khác hoàn toàn với bỏ kiểm tra cần thiết.

**“Thiết kế không hỗ trợ plugin thì không thể mở rộng.”** Không đúng. Một hàm có trách nhiệm rõ vẫn có thể được refactor thành nhiều strategy khi biến thể thực sự đến. Phải đánh giá chi phí của việc thay đổi khi có bằng chứng.

**“Đã viết code tổng quát rồi thì nên giữ cho khỏi phí.”** Đây là nguy cơ mắc kẹt vào chi phí chìm. Nếu không có consumer/hợp đồng cần giữ và cấu trúc đang làm chậm thay đổi, có thể loại bỏ có kiểm chứng.

**“Hễ option chưa dùng thì xóa ngay.”** Không nên. Nó có thể là hợp đồng với SDK ngoài, feature đang triển khai được chốt, hoặc cấu hình sử dụng qua reflection/runtime không thấy bằng tìm tham chiếu tĩnh.

**“Có một lớp factory không cần thiết thì phải xóa hết interface và adapter.”** Không nhất thiết. Có thể factory là thừa nhưng interface là boundary tốt; chọn thao tác nhỏ nhất theo trách nhiệm.

**“Chờ đủ ba implementation rồi mới thiết kế abstraction.”** Không có ngưỡng phổ quát. Hai biến thể thật có thể đã đủ để thấy điểm chung; một interface duy nhất vẫn có lý do thiết kế hiện hữu. Quyết định dựa vào khác biệt và hợp đồng, không phải số lượng.

## 15. Bài tập phân tích và lời giải gợi ý

### Bài 1. Factory “để dành” có nên giữ?

~~~ts
interface LabelGenerator {
  makeLabel(orderId: string): string;
}

class StandardLabelGenerator implements LabelGenerator {
  makeLabel(orderId: string): string {
    return "ORDER-" + orderId;
  }
}

class LabelGeneratorFactory {
  create(): LabelGenerator {
    return new StandardLabelGenerator();
  }
}
~~~

**Gợi ý:** Nếu chỉ có một nhãn cố định, không có boundary provider hay biến thể sắp triển khai, factory có thể chỉ bổ sung tầng chuyển tiếp. Một hàm **makeOrderLabel** với hợp đồng rõ có thể đủ. Nếu nhãn có locale, khách hàng hoặc plugin được hỗ trợ thật, giữ strategy/factory có thể hợp lý. Hãy kiểm tra nơi gọi, yêu cầu và test trước.

### Bài 2. Interface có một implementation nhưng vẫn cần?

Một hệ thống dùng **PaymentGateway** để cách ly SDK cổng thanh toán khỏi domain. Hiện chỉ có một provider, adapter khoảng mười dòng.

**Gợi ý:** Không đủ cơ sở gắn nhãn Speculative Generality. Đây có thể là ranh giới phụ thuộc và kiểm thử tích hợp đang có giá trị. Nếu gộp SDK vào domain, độ phụ thuộc và rủi ro thay đổi provider tăng. Đánh giá contract, xử lý lỗi, idempotency và trách nhiệm trước khi quyết định.

### Bài 3. Từ một yêu cầu CSV đến nhiều format giả định

Nhóm tạo API **exportReport(format, pageSize, templateName, password)** dù chỉ CSV được giao và PDF/XLSX trả lỗi chưa hỗ trợ.

**Gợi ý:** Hãy tách yêu cầu **đã tồn tại** (xuất CSV) khỏi giả định; xác định consumer nào thực sự truyền các tham số dự phòng. Nếu chúng chưa thuộc public contract, cân nhắc API **exportOrdersCsv** nhận dữ liệu cần thiết. Giữ test nội dung và format, đồng thời bảo vệ compatibility nếu API cũ đã được dùng ngoài.

### Bài 4. Khi nhu cầu bất ngờ đến theo chiều khác

Sau khi tạo plugin theo định dạng tệp, nhóm nhận yêu cầu xuất CSV cho một triệu dòng qua stream và chạy như background job.

**Gợi ý:** Interface **render(rows): string | Uint8Array** có thể không phù hợp vì buộc tạo toàn bộ kết quả trong bộ nhớ. Cần xác định lại hợp đồng về streaming, quyền truy cập, thời gian chạy, lỗi và lưu trữ. Đây là minh chứng rằng việc đoán trước format không bảo đảm hệ thống linh hoạt với nhu cầu thật.

### Bài 5. Xóa một tầng có thể gây lỗi nào?

Một **ReportFacade** chỉ gọi **ReportService**, nhưng facade đang gắn audit log và kiểm tra quyền xuất thông tin khách hàng bằng middleware.

**Gợi ý:** Không được xóa chỉ vì thân method ngắn. Ranh giới có trách nhiệm bảo mật và kiểm toán; bỏ nó cần thiết kế tương đương và test quyền truy cập, số lần audit, lỗi. Có thể cần đổi tên để trách nhiệm rõ hơn, thay vì Inline Class.

### Bài 6. Cần test gì trước khi Collapse Hierarchy?

Một **AbstractDiscountProcessor** có một subclass **DefaultDiscountProcessor**; lớp con không override logic nào. Nhiều use case đang tạo subclass qua DI container.

**Gợi ý:** Kiểm tra hợp đồng DI, constructor, vòng đời, public references, reflection và test kết quả; cân nhắc bỏ lớp base nếu nó không sở hữu bất biến hay boundary. Có thể chuyển thành class cụ thể với adapter tương thích khi cần. Không đổi tỷ lệ giảm hoặc logic chính sách trong cùng bước refactoring.

### Bài 7. Nhận diện bằng thay đổi thực tế

Trong ba lần release gần đây, mọi PR thêm một option cho **UniversalExporter** chỉ phục vụ CSV; PDF/XLSX vẫn chưa có yêu cầu và không có consumer. Mỗi PR phải sửa type, registry, factory và plugin.

**Gợi ý:** Đây là bằng chứng đáng xem xét Speculative Generality: phần dự đoán làm tăng phạm vi sửa đổi. Hãy kiểm tra không có consumer động/ngoài và hợp đồng nào buộc giữ, sau đó thử đơn giản hóa API qua test để xem công đọc hiểu và số tầng có giảm không. Dữ liệu lịch sử cho thấy **vấn đề đổi lan truyền**, nhưng chưa đủ để xóa an toàn nếu chưa kiểm tra boundary.

## 16. Checklist quyết định

Trước khi thêm hoặc gỡ một điểm mở rộng, hỏi:

1. **Nhu cầu nào đang có?** Có user story, consumer, contract hoặc bằng chứng vận hành không?
2. **Biến thể thật là gì?** Có bao nhiêu trường hợp, và chúng khác nhau theo chiều nào?
3. **Ai sở hữu quy tắc?** Nguồn sự thật ở domain, ứng dụng hay hạ tầng?
4. **Điều gì abstraction bảo vệ hôm nay?** Bất biến, dependency, giao thức, an toàn hoặc chỉ một dự đoán?
5. **Nếu bỏ, hành vi nào thay đổi?** Kết quả, lỗi, thứ tự, side effect, API, transaction, security?
6. **Nếu giữ, phải bảo trì những gì?** Hook không dùng, config, nhánh, test, registry và integration?
7. **Có phương án đơn giản hơn không?** Hàm có tên rõ, interface nhỏ, adapter duy nhất, hoặc đặt logic về chủ sở hữu?
8. **Có test và bằng chứng để kiểm chứng quyết định không?** So sánh trên thay đổi thật thay vì suy từ cảm giác.

Nếu trả lời “chúng ta xây vì **có thể** cần trong tương lai” nhưng không tìm thấy hợp đồng hoặc ranh giới hiện tại được bảo vệ, hãy coi đó là **giả thuyết Speculative Generality** để điều tra. Nếu có nhu cầu và bằng chứng đủ mạnh, vẫn có thể giữ abstraction dù rất nhỏ.

## 17. Tổng kết

**Speculative Generality** là thiết kế tổng quát **trước khi hiểu đủ những biến thể hoặc thay đổi thực tế**, khiến phần mềm phải mang theo interface, hierarchy, option, registry hoặc hook chưa phục vụ một nhu cầu rõ. Nó gây chi phí đọc hiểu, kiểm thử, coupling và đôi khi khiến việc mở rộng sau này còn khó hơn vì đã đoán sai chiều thay đổi.

Hãy bắt đầu từ **yêu cầu hiện tại, trách nhiệm và hợp đồng thực**, không từ nỗi lo “biết đâu sau này cần”. Khi có biến thể thật, dùng chúng để xác định điểm chung và chọn trừu tượng phù hợp. Khi gặp cấu trúc dự đoán thừa, xác minh consumer và hành vi, bảo vệ test rồi cân nhắc **Inline Class, Collapse Hierarchy, Remove Parameter** hoặc xóa code không còn giá trị. Đồng thời **giữ những ranh giới giúp cách ly hạ tầng, bảo vệ bất biến, bảo mật và tính tương thích**.

Một thiết kế dễ bảo trì không phải thiết kế có nhiều điểm mở rộng nhất, mà là thiết kế **đủ rõ để giải quyết vấn đề hiện tại và đủ đơn giản để điều chỉnh khi tương lai thật sự xuất hiện**.
