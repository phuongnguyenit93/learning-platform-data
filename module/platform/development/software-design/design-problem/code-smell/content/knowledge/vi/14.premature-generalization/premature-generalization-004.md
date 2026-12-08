# Đánh giá chi phí đọc hiểu và bảo trì của khả năng chưa cần

Một hệ thống chỉ cần xuất báo cáo doanh thu dưới dạng CSV, nhưng code đã có `IReportPlugin`, `AbstractReportExporter`, `ExporterFactory`, một registry và các cờ cấu hình `enablePdf`, `enableSpreadsheet`. Chưa có khách hàng yêu cầu PDF hay bảng tính; những đường xử lý này chưa chạy. Tưởng như “chuẩn bị để dễ mở rộng”, đội phát triển lại phải mở nhiều file, dựng nhiều đối tượng và kiểm tra nhiều trường hợp không xảy ra chỉ để đổi tên một cột CSV.

Đó là tình huống đáng điều tra của **Premature Generalization** (*tổng quát hóa sớm*): xây dựng abstraction và điểm biến thiên cho **nhu cầu chưa được xác nhận**, khiến hệ thống phải trả chi phí ở hiện tại để đổi lấy một lợi ích tương lai còn chưa chắc xuất hiện. Đánh giá đúng không phải là “thấy interface thì xóa”, mà là hỏi **chi phí đọc hiểu và bảo trì đang phát sinh là gì, lợi ích nào có thật, và trì hoãn abstraction có khó hơn không**.

Bài thuộc chương **Tổng quát hóa sớm** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module tập trung nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn refactoring phù hợp. Trong bài này, người học sẽ đánh giá **giá trị hiện tại của khả năng mở rộng** và lựa chọn thiết kế đủ đơn giản nhưng không phá các ranh giới cần thiết.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện khả năng mở rộng mới chỉ được dự đoán: interface, inheritance, factory, registry, hook, cấu hình và các nhánh chưa dùng.
2. Phân tích **chi phí nhận thức, chi phí thay đổi, chi phí kiểm thử và chi phí vận hành** của abstraction chưa cần.
3. Phân biệt **tổng quát hóa sớm** với **ranh giới thật sự có yêu cầu** như adapter thanh toán, cổng lưu trữ, phiên bản API hay cơ chế plugin đã được công bố.
4. Dùng code, test, người dùng, lịch sử thay đổi và số liệu có ngữ cảnh để đánh giá lựa chọn **giữ, thu gọn hoặc trì hoãn**.
5. Đơn giản hóa cấu trúc theo từng bước mà vẫn bảo toàn hành vi, hợp đồng công khai, quyền truy cập và side effect.

## 1. Thế nào là tổng quát hóa sớm?

**Generalization** là đưa những điểm chung thực sự của nhiều trường hợp vào một mô hình hoặc abstraction. Nó có thể rất hữu ích khi nhiều implementation đã tồn tại, quy tắc chung ổn định và có một ranh giới thay đổi rõ ràng.

**Premature Generalization** xảy ra khi việc tổng quát hóa được thực hiện **trước khi có đủ bằng chứng về nhu cầu và sự biến thiên**. Vì chưa biết những trường hợp tương lai sẽ thực sự khác nhau ở đâu, abstraction ban đầu thường dự đoán sai: interface định nghĩa quá rộng, callback thiếu dữ liệu, configuration chứa nhiều cờ không tương thích, hoặc hệ phân cấp class không khớp với biến thể xuất hiện sau này.

Ví dụ, thay vì giải quyết “xuất doanh thu ra CSV”, thiết kế cố giải quyết trước “hỗ trợ mọi định dạng báo cáo, mọi loại nguồn dữ liệu và mọi cơ chế xuất trong tương lai”. Đây là **mở rộng phạm vi bài toán** chứ chưa chắc là cải thiện thiết kế.

### 1.1. Dấu hiệu và giả thuyết

| Quan sát | Vì sao đáng điều tra? | Điều cần xác minh trước khi kết luận |
| --- | --- | --- |
| Interface chỉ có một implementation | Có thể chỉ thêm một tầng chuyển tiếp | Interface có bảo vệ dependency boundary hay public contract thật không? |
| Abstract class với hook rỗng | Chưa có hành vi dùng extension point | Hook có là contract cho plugin hoặc subclass bên ngoài không? |
| Factory luôn trả cùng một class | Quy trình tạo có thể bị bọc không cần thiết | Có scope, cấu hình, lifecycle hay khả năng thay thế đã cần hiện tại không? |
| Registry có một key, không thể đăng ký runtime | Nhiều bước cấu hình để chọn một giá trị cố định | Có consumer đang phụ thuộc registry/API không? |
| Các cờ `enableX` luôn `false` | Phải đọc và test những nhánh không chạy | Cờ có nằm trong rollout hoặc thỏa thuận triển khai sắp tới không? |
| Template/generic type rất phức tạp | Khó tìm đầu vào/đầu ra thực tế khi đọc code | Có nhiều caller thực sự cần sự tổng quát này không? |
| Một đường gọi đi qua nhiều lớp forwarding | Tăng việc điều hướng khi debug | Mỗi tầng có validation, authorization, policy hoặc compatibility value không? |

Đây là **tín hiệu để chẩn đoán**, không phải quy tắc “một implementation là xấu”. Một interface ở ranh giới thanh toán có thể vẫn rất quan trọng dù hiện chỉ có một nhà cung cấp. Ngược lại, một factory có ba implementation chỉ khác tên nhưng không còn được dùng cũng có thể là chi phí thừa.

### 1.2. YAGNI và giới hạn của nguyên tắc

**YAGNI — You Aren't Gonna Need It** nhắc ta tránh xây tính năng khi chưa có nhu cầu. Tuy nhiên, YAGNI **không có nghĩa chỉ viết code cho đúng một đầu vào hôm nay** hoặc bỏ qua mọi yêu cầu kiến trúc.

Một ranh giới có thể đáng đầu tư ngay khi:

- Hệ thống **đã tích hợp** dịch vụ ngoài cần tách vendor khỏi nghiệp vụ.
- Có **nhiều phiên bản đang chạy song song** hoặc hợp đồng tích hợp đã công bố.
- Yêu cầu về **bảo mật, phân quyền, audit hoặc transaction** buộc có một lớp kiểm soát.
- Một chiến lược **thay thế dependency để test** đã được sử dụng và giảm coupling thật.
- Một kế hoạch mở rộng có **đặc tả, người sở hữu, thời hạn và consumer** cụ thể, không chỉ một ý tưởng.

Vì vậy, câu hỏi không chỉ là “có dùng ngay không?”, mà còn là **“lợi ích hoặc nghĩa vụ cụ thể nào biện minh cho chi phí của tầng này?”**

## 2. Chi phí đọc hiểu: mỗi abstraction thêm việc gì cho người đọc?

Một abstraction hữu ích giúp **ẩn chi tiết không liên quan** và cung cấp một tên/hợp đồng có nghĩa. Một abstraction đoán trước tương lai có thể làm ngược lại: để hiểu một thao tác đơn giản, người đọc phải lần qua interface, base class, factory, registry, cấu hình và implementation.

### 2.1. Các loại chi phí nhận thức

| Chi phí | Dấu hiệu trong công việc hằng ngày | Câu hỏi kiểm chứng |
| --- | --- | --- |
| **Định vị hành vi** | Mở năm file mới tìm thấy phép tính hoặc formatter thật | Người đọc có biết đi từ API đến implementation bằng đường nào không? |
| **Xây mô hình trong đầu** | Phải hiểu `strategy`, `provider`, `resolver`, `factory` chỉ để gọi một rule | Các khái niệm ấy tương ứng với khác biệt nghiệp vụ có thật không? |
| **Phân tích nhánh không tồn tại** | Trước khi sửa, phải xác định PDF/XLSX/legacy adapter có được bật không | Có bằng chứng runtime hoặc consumer cho các nhánh đó không? |
| **Hiểu cấu hình** | Kết quả phụ thuộc registry key và flag nằm ngoài nơi gọi | Có cách xác định cấu hình thực của deployment rõ ràng không? |
| **Hiểu nơi sở hữu** | Không biết nên sửa ở `Engine`, `Strategy` hay `Factory` | Abstraction có làm rõ ownership hay chỉ nhân tên gọi? |
| **Onboarding và review** | PR thêm một formatter buộc giải thích framework plugin nội bộ | Có giảm thời gian hiểu hơn so với hàm/module đơn giản không? |

Không thể kết luận chỉ từ “số file mở”. Một hệ thống cần tách miền khỏi hạ tầng có thể phải đi qua nhiều file **vì các ranh giới là thật**. Cần so sánh **chi phí đọc hiểu với thông tin và sự cô lập mà mỗi tầng cung cấp**.

### 2.2. Một câu hỏi review hữu ích

> Nếu xóa tầng này, người đọc có mất **một khái niệm, một ràng buộc hoặc một hợp đồng thật sự quan trọng** hay chỉ mất một bước chuyển tiếp?

Nếu chỉ mất một bước chuyển tiếp, đó là ứng viên đơn giản hóa. Nếu mất việc kiểm tra quyền, chuyển đổi JSON V1 hoặc ranh giới transaction, tầng ấy có thể rất đáng giữ, dù thân hàm chỉ vài dòng.

## 3. Chi phí bảo trì: cấu trúc dự phòng vẫn phải được giữ đồng bộ

Một điểm mở rộng “chưa dùng” không hẳn miễn phí. Nó có thể tạo ra công việc mỗi khi sửa **kiểu dữ liệu, cách kiểm thử, cách cấu hình, tên API hoặc môi trường build**.

| Nhóm chi phí | Ví dụ cụ thể | Khi nào tác động rõ? |
| --- | --- | --- |
| **Change propagation** | Đổi `RevenueRow` kéo theo `IExporter`, factory, registry và mock | Một thay đổi nhỏ buộc sửa nhiều nơi |
| **Test surface** | Phải dựng fake registry và factory cho test CSV | Test một chức năng cần nhiều đối tượng không liên quan |
| **Invalid states** | API chấp nhận `"pdf"` nhưng không có renderer PDF | Người gọi phải xử lý lỗi cho khả năng chưa từng hỗ trợ |
| **Configuration drift** | Flag vô hiệu vẫn hiện ở nhiều môi trường | Người vận hành không biết tổ hợp nào được phép |
| **Compatibility burden** | Interface/hook đã export được client ngoài dùng | Không thể xóa mà không đánh giá semver/migration |
| **Đánh giá tác động và review** | Phải rà cả hierarchy khi đổi một dòng formatter | Tăng rủi ro bỏ sót một implementation |
| **Cập nhật tài liệu** | Hướng dẫn plugin nói về định dạng chưa tồn tại | Tài liệu và code dễ lệch khỏi khả năng thật |
| **Hiệu năng/tài nguyên** | Tạo object, registry lookup, reflection trên hot path | Chỉ thành rủi ro khi được đo hoặc có cơ sở tải thực tế |

Chi phí không chỉ là số dòng code. **Chi phí quan trọng là một thay đổi đã có nhu cầu phải chạm bao nhiêu nơi, hiểu bao nhiêu ranh giới và chứng minh những hành vi nào không bị ảnh hưởng.**

Không nên tuyên bố mọi interface gây chậm đáng kể. Phần lớn abstraction ứng dụng có chi phí runtime nhỏ so với IO; khi hiệu năng là yếu tố quyết định, phải **đo trong ngữ cảnh**, không dùng phỏng đoán để biện minh cho xóa tầng.

## 4. Ví dụ trước refactoring: một CSV nhưng thiết kế cho mọi định dạng

Giả định hệ thống có use case duy nhất là **xuất báo cáo doanh thu ngày dưới dạng CSV**. Chưa có yêu cầu PDF, XLSX hay plugin từ bên ngoài. Dữ liệu `dayIso` đã được chuẩn hóa thành ngày ISO và `totalVnd` là số nguyên VND đã được kiểm tra ở ranh giới nhập; việc escaping CSV tùy nguồn dữ liệu cần được đánh giá riêng khi áp dụng cho dữ liệu tự do.

### 4.1. Hợp đồng đang cần

- Đầu vào: danh sách doanh thu theo ngày.
- Đầu ra: chuỗi CSV, dòng header `day,total_vnd`.
- Không làm IO, không ghi file hoặc gửi email.
- Thứ tự các dòng giữ nguyên thứ tự danh sách đầu vào.
- Chỉ có định dạng `csv`; **chưa có caller nào cần `pdf` hoặc `xlsx`**.

Các kiểu dữ liệu:

~~~typescript
type RevenueRow = Readonly<{
  dayIso: string;
  totalVnd: number;
}>;

type ExportFormat = "csv" | "pdf" | "xlsx";

interface ReportExporter {
  readonly format: ExportFormat;
  render(rows: readonly RevenueRow[]): string;
}
~~~

### 4.2. Cấu trúc được tổng quát hóa quá sớm

~~~typescript
class CsvExporter implements ReportExporter {
  readonly format = "csv";

  render(rows: readonly RevenueRow[]): string {
    const dataRows = rows.map(
      row => row.dayIso + "," + row.totalVnd
    );
    return ["day,total_vnd", ...dataRows].join("\n");
  }
}

class ReportExporterRegistry {
  private readonly exporters = new Map<ExportFormat, ReportExporter>();

  register(exporter: ReportExporter): void {
    this.exporters.set(exporter.format, exporter);
  }

  resolve(format: ExportFormat): ReportExporter {
    const exporter = this.exporters.get(format);
    if (!exporter) {
      throw new Error("Unsupported report format: " + format);
    }
    return exporter;
  }
}

class ReportExporterFactory {
  createRegistry(): ReportExporterRegistry {
    const registry = new ReportExporterRegistry();
    registry.register(new CsvExporter());
    return registry;
  }
}

class RevenueReportEngine {
  constructor(private readonly registry: ReportExporterRegistry) {}

  export(rows: readonly RevenueRow[], format: ExportFormat): string {
    return this.registry.resolve(format).render(rows);
  }
}

const registry = new ReportExporterFactory().createRegistry();
const engine = new RevenueReportEngine(registry);
const csv = engine.export([
  { dayIso: "2026-12-01", totalVnd: 200_000 }
], "csv");
~~~

Hệ thống phải đọc hoặc thiết lập `ReportExporter`, `CsvExporter`, `ReportExporterRegistry`, `ReportExporterFactory` và `RevenueReportEngine` dù người dùng chỉ yêu cầu một chuỗi CSV. `ExportFormat` thậm chí công bố hai giá trị mà runtime không hỗ trợ.

**Chẩn đoán có điều kiện:** Nếu thực sự không có consumer/plugin/biến thể, đây là ứng viên **Premature Generalization**. Nếu registry nhận exporter do module ngoài đăng ký ở runtime, hoặc sản phẩm có hợp đồng plugin đã công bố, đánh giá sẽ khác. Không được xóa dựa trên ví dụ số class mà không kiểm tra bối cảnh.

### 4.3. Phân tích từng lớp: chi phí và giá trị thực tế

| Thành phần | Đang làm gì? | Giá trị riêng đã có trong giả định? | Chi phí thêm vào |
| --- | --- | --- | --- |
| `ReportExporter` | Định nghĩa hợp đồng chung cho các format | Chưa có implementation thứ hai hoặc consumer của interface | Thêm tầng type và nơi phải sửa khi đổi chữ ký |
| `CsvExporter` | Tạo chuỗi CSV | Có: đây là hành vi cần thiết | Không nhất thiết phải là class |
| `ReportExporterRegistry` | Tìm exporter theo format | Chưa: chỉ một key được đăng ký | Lookup, error path, cấu hình và test giả định |
| `ReportExporterFactory` | Tạo registry với CSV | Chưa rõ; hiện chỉ có một cách khởi tạo | Một tầng dựng object và phụ thuộc |
| `RevenueReportEngine` | Chuyển lời gọi tới exporter được chọn | Chưa rõ: không thêm policy/side effect | Thêm đường điều hướng |
| `ExportFormat` | Đưa ra `csv/pdf/xlsx` | CSV có thật; PDF/XLSX chưa được hỗ trợ | Trạng thái đầu vào hợp lệ về type nhưng lỗi ở runtime |

Từng lớp có thể hợp lý **trong một bối cảnh khác**. Đánh giá không dựa vào “class nào nhiều dòng”, mà vào **lợi ích thực tế mà lớp mang lại cho use case và hợp đồng đã tồn tại**.

## 5. Sau refactoring: giải quyết đúng nhu cầu hiện có

Khi đã xác minh code chỉ dùng nội bộ và hợp đồng chỉ có CSV, có thể giữ một hàm thuần:

~~~typescript
type RevenueRow = Readonly<{
  dayIso: string;
  totalVnd: number;
}>;

function renderRevenueCsv(
  rows: readonly RevenueRow[]
): string {
  const dataRows = rows.map(
    row => row.dayIso + "," + row.totalVnd
  );
  return ["day,total_vnd", ...dataRows].join("\n");
}

const csv = renderRevenueCsv([
  { dayIso: "2026-12-01", totalVnd: 200_000 }
]);
~~~

Phiên bản này giữ **cùng công thức và đầu ra của CSV implementation trước**, nhưng không còn hứa hỗ trợ hai định dạng chưa có. Người mới đến chỉ cần mở một hàm để hiểu luồng tạo CSV.

**Điểm quan trọng:** Đây không có nghĩa mọi báo cáo đều phải xuất qua một hàm. Nếu hiện tại có quyền truy cập, nguồn dữ liệu hoặc side effect cần orchestration, có thể giữ một **application service**; chỉ phần chọn format dự phòng mới là ứng viên bỏ đi. Tránh từ “xóa framework” nhảy sang “đưa cả SQL, định dạng và gửi email vào một hàm” vì dễ tạo **Long Method** hoặc **Large Class**.

### 5.1. Đo tác dụng sau khi đơn giản hóa

| Câu hỏi so sánh | Trước (ví dụ) | Sau (ví dụ) |
| --- | --- | --- |
| Muốn tìm nơi tạo header CSV, cần đi qua những thành phần nào? | Engine → Registry → Exporter | Hàm `renderRevenueCsv` |
| Test CSV phải dựng gì? | Registry, factory/engine hoặc trực tiếp exporter | Chỉ cung cấp mảng `RevenueRow` |
| Caller có thấy tùy chọn chưa hỗ trợ? | `pdf`, `xlsx` vẫn thuộc `ExportFormat` | Chỉ công bố hàm CSV |
| Đổi tên một cột CSV nên sửa ở đâu? | `CsvExporter`, và có thể test/mocks/config liên quan | Một hàm và test của hàm |
| Có thể thêm PDF khi có nhu cầu thật? | Có thể thêm implementation vào registry | Có thể thêm hàm/module riêng, rồi tổng quát hóa nếu hai luồng đủ giống |

Đây là **so sánh định tính của ví dụ**, không phải số liệu đo trên repository thật. Có những hệ thống sẽ không đạt lợi ích này nếu factory đã là một phần của public SDK hoặc registry hỗ trợ plugin bên ngoài.

### 5.2. Giữ “đường mở” mà không xây cả framework

Có thể đặt `renderRevenueCsv` trong module `reporting/export` với tên và contract rõ. Khi PDF trở thành yêu cầu thật, tạo `renderRevenuePdf` hoặc một adapter phù hợp; sau đó **so sánh hai implementation** để xác định điểm chung thực tế.

Lựa chọn này giúp **trì hoãn cam kết thiết kế** (defer commitment), chứ không ngăn mở rộng. Việc tách module theo trách nhiệm đã có thường rẻ hơn và ít giả định hơn việc thiết kế sẵn một hệ thống plugin tổng quát.

## 6. Đánh giá chi phí: dùng mô hình ra quyết định thay vì cảm giác

Một cách đơn giản là mô tả **tổng chi phí kỳ vọng** của hai phương án. Đây là công cụ suy nghĩ, **không phải công thức đo chính xác tự động**:

\[
C_{\text{giữ abstraction}} =
C_{\text{đọc}} + C_{\text{thay đổi}} + C_{\text{test}} +
C_{\text{vận hành}} + C_{\text{tương thích}}
\]

\[
C_{\text{trì hoãn}} =
C_{\text{thiết kế đơn giản hôm nay}} +
P(\text{cần mở rộng}) \times
C_{\text{đưa abstraction vào sau}}
\]

Khi có nhu cầu hiện hữu, thêm lợi ích của abstraction: cô lập vendor, bảo đảm contract, quản lý các biến thể đang chạy và giảm sửa nhiều nơi. Không nên lấy một con số xác suất tùy tiện rồi coi phép tính là kết luận khoa học. Mục tiêu là **nêu rõ giả định và những chi phí đang bị bỏ qua**.

### 6.1. Đừng biến mô hình thành điểm số giả chính xác

Một nhóm có thể lập thang **Thấp / Trung bình / Cao** cho từng yếu tố:

| Yếu tố | Câu hỏi định tính | Bằng chứng có thể thu thập |
| --- | --- | --- |
| Chi phí đọc hiểu hiện tại | Có mất nhiều bước để tìm code chạy thật? | Trải nghiệm review, call graph, thời gian điều tra issue |
| Chi phí thay đổi | Một sửa nhỏ phải cập nhật bao nhiêu tầng và mocks? | Diff/PR gần đây, file thay đổi, lỗi bỏ sót |
| Chi phí test | Test một quy tắc có cần nhiều setup không liên quan? | Test fixtures, thời gian setup, coupling giả |
| Khả năng cần mở rộng | Có requirement, roadmap có owner, client hoặc SLA không? | Ticket đã chấp nhận, contract, nhu cầu sản phẩm thực |
| Chi phí tạo abstraction sau | Sau này chuyển đổi API có gây migration lớn không? | Số consumer và tính ổn định của contract hiện tại |
| Rủi ro phá ranh giới khi bỏ | Có lộ infrastructure, auth hoặc schema bên ngoài không? | Kiến trúc dependency, security review, consumer tests |

Từ đó đưa ra **quyết định kèm điều kiện**: giữ một adapter vì nó bảo vệ API V1; bỏ registry không có plugin; giữ module báo cáo với hàm CSV thuần; xem lại việc thiết kế strategy khi có format thứ hai.

### 6.2. Ví dụ ước lượng minh họa, không phải đo đạc thực tế

Giả sử trong ba PR gần nhất của **một dự án giả định**, mỗi thay đổi nhỏ về CSV buộc reviewer theo dấu năm thành phần, còn hệ thống chỉ có một format. Nếu chuyển sang hàm thuần, reviewer chỉ cần mở một module và một bộ test. Đây là tín hiệu rằng **chi phí đọc hiểu hiện tại** đang cao hơn giá trị mà registry tạo ra.

Tuy nhiên, giả sử đồng thời có một đối tác đã ký hợp đồng sẽ cung cấp exporter PDF qua plugin công khai trong quý tới. Khi đó việc bỏ registry có thể tạo ra **chi phí tái tích hợp** và phá public API lớn hơn chi phí giữ lại. Cùng một cấu trúc kỹ thuật có thể dẫn tới quyết định khác nhau vì **bằng chứng về nhu cầu** khác nhau.

## 7. Chỉ số nào có ích và giới hạn của chúng

| Chỉ số hoặc tín hiệu | Dùng để quan sát | Nguy cơ diễn giải sai |
| --- | --- | --- |
| Số interface / implementation | Nơi nào có khả năng tổng quát hóa nhưng ít biến thể | Một port cho database hiện tại vẫn có giá trị |
| Tỷ lệ forward-only method | Có nhiều lớp trung gian không bổ sung hành vi? | Facade hoặc adapter tương thích có thể cố ý forward |
| Độ sâu đường gọi / số lần nhảy file | Chi phí tìm hành vi thật | Đường gọi dài không tự chứng minh mỗi tầng thừa |
| Số nhánh feature flag chưa dùng | Phạm vi trạng thái phần mềm phải hiểu/test | Có thể thuộc rollout đang diễn ra |
| Số tham số generic/config | Mức phức tạp chữ ký và tổ hợp cấu hình | Generic thư viện lõi có thể phục vụ hàng nghìn caller |
| Số test doubles cần cho một unit test | Coupling/chi phí setup của thao tác nhỏ | Integration test có chủ đích cần nhiều dependency |
| Code churn/co-change | Các tầng có phải đổi đồng thời vì một thay đổi không? | Thay API hoặc migration có thể chính đáng |
| Lỗi do sai cấu hình hoặc extension point | Chi phí rủi ro có thật | Thiếu lỗi được ghi nhận không có nghĩa rủi ro bằng không |
| Số plugin/consumer đang dùng ngoài repository | Giá trị của contract hoặc extension point | Search cục bộ có thể bỏ sót người dùng ngoài |

**Không áp ngưỡng máy móc** như “interface có một implementation phải xóa” hoặc “trên ba tầng là quá sâu”. Hãy dùng số liệu để tìm **điểm nóng**, rồi kiểm tra mục đích từng ranh giới và yêu cầu thay đổi thực tế.

### 7.1. Các câu hỏi cho review hoặc phỏng vấn developer

- Khi thêm một cột CSV, anh/chị phải sửa ở đâu? Vì sao?
- Có caller nào gửi `format = "pdf"` hoặc `"xlsx"` không? Nếu không, chúng được mô tả trong hợp đồng nào?
- Registry có được nạp từ plugin ngoài hoặc chọn theo tenant ở runtime không?
- Nếu bỏ factory, có làm mất scope, dependency injection hoặc quản lý resource nào không?
- Có test nào phải mock toàn bộ framework xuất báo cáo chỉ để kiểm tra header CSV không?
- Nếu định dạng thứ hai xuất hiện, cần thay phần nào của public API và dữ liệu hiện có?

Câu trả lời có dẫn chứng đáng tin hơn suy đoán về “kiến trúc chuẩn”. Nếu chưa được phép hoặc chưa có khả năng kiểm tra consumer bên ngoài, ghi rõ **chưa đủ dữ liệu để xóa**.

## 8. Những điểm mở rộng nhỏ nhưng có giá trị ngay

Không phải cứ trì hoãn tổng quát hóa là gộp toàn bộ code vào một khối khó thay đổi. Có thể giữ những **ranh giới tối thiểu theo trách nhiệm thật**.

### 8.1. Tách tính toán thuần khỏi IO

~~~typescript
type RevenueRow = {
  dayIso: string;
  totalVnd: number;
};

interface RevenueReader {
  readDailyRevenue(month: string): Promise<RevenueRow[]>;
}

async function generateMonthlyRevenueCsv(
  month: string,
  reader: RevenueReader
): Promise<string> {
  const rows = await reader.readDailyRevenue(month);
  return renderRevenueCsv(rows);
}
~~~

`RevenueReader` có thể đáng tồn tại **ngay hôm nay** vì nó phân biệt việc đọc dữ liệu từ storage với việc render CSV, cho phép test một chính sách ở ranh giới rõ. Nhưng nếu code chỉ chạy trong một script rất nhỏ và không có nhu cầu thay storage, một hàm đọc cụ thể được truyền trực tiếp hoặc module tách vừa đủ cũng có thể hợp lý.

Chú ý: đoạn này minh họa một **port hạ tầng**, không phải đề xuất tạo interface cho mọi hàm. Việc quyết định giữ interface phụ thuộc kiến trúc, tần suất test và nhu cầu thực.

### 8.2. Giữ public API ổn định khi thay nội bộ

Một client có thể đang gọi `GET /reports/revenue.csv?month=2026-12`. Hệ thống có thể đổi implementation từ registry sang `renderRevenueCsv` nhưng **vẫn giữ HTTP route, Content-Type, encoding, tên cột và cách báo lỗi**. Khi đó phần cấu trúc bên trong được đơn giản hóa mà consumer không cần đổi.

Nếu `RevenueReportEngine.export(rows, format)` là **public SDK API** và caller đã dùng `format = "csv"`, không thể chỉ xóa method rồi tuyên bố refactor bảo toàn hành vi. Cần giữ **compatibility adapter** hoặc thực hiện deprecation/versioning có kiểm soát.

### 8.3. Chuẩn bị chỗ thay đổi bằng tên và module, không phải cấu hình dự phòng

Một hàm `renderRevenueCsv` với đầu vào/đầu ra rõ, không có side effect và test dữ liệu biên là điểm khởi đầu tốt. Nếu sau này xuất hiện PDF, có thể tạo `renderRevenuePdf`. Chỉ khi thấy **hai dòng biến thiên thật**, nhóm mới quyết định cần strategy, factory, plugin registry hay chỉ hai hàm riêng.

Đây là lựa chọn **để dành khả năng thay đổi**, khác với **xây trước mọi dạng thay đổi có thể tưởng tượng**.

## 9. Khi nào tổng quát hóa sớm không phải là chẩn đoán đúng?

### 9.1. Interface bảo vệ nguồn dữ liệu bên ngoài

~~~typescript
interface PaymentGateway {
  charge(request: ChargeRequest): Promise<ChargeResult>;
}

class CheckoutService {
  constructor(private readonly gateway: PaymentGateway) {}

  async charge(request: ChargeRequest): Promise<ChargeResult> {
    return this.gateway.charge(request);
  }
}
~~~

Trong ví dụ rút gọn, `ChargeRequest` và `ChargeResult` là hợp đồng giả định. Một port có **một adapter của nhà cung cấp đang dùng** vẫn có thể giúp nghiệp vụ không phụ thuộc SDK, tách test và giữ hướng dependency. Đồng thời, `CheckoutService` nếu chỉ forward đúng một method mà không giữ use case hoặc trách nhiệm khác có thể đáng điều tra theo **Middle Man**. Đánh giá hai vấn đề **riêng biệt**; không xóa cả port chỉ vì service mỏng.

### 9.2. Hook hoặc registry là một phần của hợp đồng plugin

Một framework có thể public các hook dù repository chính chưa có subclass. Plugin bên ngoài có thể dùng chúng. “Không tìm thấy implementation trong repo” không chứng minh “không ai dùng”. Cần tài liệu contract, telemetry phù hợp, danh sách consumer và kế hoạch migration trước khi xóa.

### 9.3. Cấu hình cho yêu cầu bảo mật, vận hành hoặc tuân thủ

Một flag chưa bật ở production có thể phục vụ **rollout có kiểm soát**, kiểm thử an toàn hoặc yêu cầu compliance; một adapter mỏng có thể thực hiện kiểm tra quyền, audit, retry idempotent hoặc chuyển phiên bản schema. Số dòng ít không thể phản ánh hậu quả khi bỏ ranh giới.

### 9.4. Các biến thể đang tồn tại nhưng sống ở nơi khác

Trong kiến trúc nhiều dịch vụ, repository hiện tại có thể chỉ giữ một implementation; các consumer khác đã tích hợp qua contract ổn định. Việc “gom về một hàm” có thể làm tăng coupling giữa các đội hoặc buộc các dịch vụ deploy cùng lúc. Đánh giá không được giới hạn ở một thư mục source code nếu ranh giới công khai thực sự liên quan.

## 10. Phân biệt Premature Generalization với các smell gần nhau

| Smell | Câu hỏi chẩn đoán riêng | Quan hệ với tổng quát hóa sớm |
| --- | --- | --- |
| **Speculative Generality** | Các extension point có được tạo vì biến thể chưa có không? | Rất gần về ý nghĩa; Premature Generalization nhấn mạnh **thời điểm và chi phí** của sự tổng quát hóa |
| **Lazy Element** | Thành phần nhỏ có tạo đủ giá trị để tồn tại không? | Một factory dự phòng có thể đồng thời là Lazy Element |
| **Middle Man** | Lớp có chủ yếu forward sang đối tượng khác không? | Nhiều tầng dự phòng có thể tạo chuỗi ủy quyền thừa |
| **Long Method** | Một hàm có ôm nhiều bước, mức trừu tượng hoặc trách nhiệm không? | Xóa abstraction sai mà dồn mọi việc vào một hàm có thể tạo Long Method |
| **Large Class** | Một lớp có nhiều lý do thay đổi không liên quan không? | Gom các strategy vào một “Manager” khổng lồ có thể làm xuất hiện Large Class |
| **Duplicate Code** | Cùng một tri thức nghiệp vụ có được duy trì ở nhiều nơi không? | Quá sợ trùng lặp có thể thúc đẩy abstraction trước khi biết các quy tắc có thật sự giống nhau |
| **Feature Envy** | Hành vi đang dùng quá nhiều dữ liệu của đối tượng khác có nên chuyển trách nhiệm không? | Chuyển method cần xác định owner, không chỉ tạo interface chung |
| **Shotgun Surgery** | Một yêu cầu thay đổi có làm sửa nhiều vùng không? | Generalization sai có thể khiến thay chữ ký đi qua nhiều lớp; nhưng tách đúng policy có thể giảm các điểm sửa |

Ví dụ, hai mức giảm 10% của hai bộ phận khác nhau **có thể tình cờ giống nhau**. Trích một `UniversalDiscountStrategy` chỉ vì muốn “đỡ Duplicate Code” có thể là tổng quát hóa sớm và tạo coupling sai. Cần xác minh chúng có **cùng nguồn quy tắc và lý do thay đổi** hay không.

Ngược lại, một helper chung cho chính sách giá đã được sử dụng ở ba kênh với cùng phiên bản có thể là nguồn sự thật cần thiết, **không phải** premature generalization chỉ vì dùng abstraction.

## 11. Quy trình đơn giản hóa có kiểm chứng

Không nên xóa registry, factory hoặc interface ngay sau khi thấy chúng ít dùng. Một thay đổi an toàn cần xác nhận quyền sở hữu, API, dữ liệu và behavior trước.

1. **Lập bản đồ cấu trúc:** các entry point, caller, interface, implementation, registry, hook, flag, dependency và public export.
2. **Xác minh nhu cầu:** tìm người sở hữu, yêu cầu hiện tại, consumer, lộ trình đã cam kết, plugin hoặc deployment đang dùng biến thể nào.
3. **Ghi lại chi phí hiện tại:** một thay đổi nhỏ phải đọc/sửa/test bao nhiêu thành phần và vì sao; ghi con số có nguồn nếu đo được.
4. **Phân loại ranh giới:** đâu là logic nghiệp vụ, đâu là adapter/hợp đồng cần giữ, đâu là framework dự phòng thật sự không có user.
5. **Bảo vệ hành vi trước khi sửa:** test đầu ra, lỗi, thứ tự side effect, validation, quyền, serialization, API contract và các đường runtime cần thiết.
6. **Đơn giản hóa phần ít rủi ro trước:** thay factory một implementation hoặc bỏ cấu hình chết khi đã xác minh; có thể giữ adapter nếu còn caller cũ.
7. **Đổi call site theo từng bước:** không đồng thời thay mọi public interface, serialization và logic miền chỉ để đạt ít lớp hơn.
8. **Chạy kiểm chứng liên quan và đọc diff:** test, typecheck, build, integration/consumer test nếu có ranh giới ngoài.
9. **Đánh giá lại chi phí và coupling:** call path ngắn hơn chưa? Test bớt setup không liên quan chưa? Có tạo Long Method hoặc bỏ sót contract không?
10. **Ghi lý do và điều kiện xem lại:** nếu xuất hiện biến thể thật, khi nào cần xây abstraction mới?

Nếu phát hiện hành vi cũ sai hoặc cờ chưa triển khai che lỗi bảo mật, hãy xử lý yêu cầu sửa bug/mitigation **riêng với refactoring cấu trúc** khi khả thi. Đừng vô tình “sửa chính sách” trong một PR chỉ tuyên bố dọn framework.

### 11.1. Chọn kỹ thuật theo loại chi phí

| Kết luận | Kỹ thuật có thể phù hợp | Cần bảo vệ |
| --- | --- | --- |
| Hàm wrapper chỉ gọi một biểu thức và tên không thêm thông tin | **Inline Function** | Không nhân bản quy tắc nghiệp vụ hoặc đổi semantics |
| Class mỏng không invariant/hợp đồng, chỉ dùng một nơi | **Inline Class** | Không chuyển trách nhiệm sang sai owner |
| Tầng forwarding không giữ boundary | **Remove Middle Man** | Không lộ DB/SDK hoặc bỏ auth/cache/audit |
| Base class, hook chưa cần, chỉ một subclass | **Collapse Hierarchy**, bỏ hook không dùng | Plugin ngoài, protected/public API và test behavior |
| Factory luôn tạo một implementation, không lifecycle đặc biệt | Đơn giản hóa wiring hoặc tạo trực tiếp | Scope, transaction, resource lifetime |
| Flag/nhánh hoàn toàn chết và không còn consumer | **Remove Dead Code** sau xác minh | Dynamic lookup, config, migration/rollback |
| Abstraction phục vụ API đã phát hành | Giữ **compatibility adapter**, có deprecation plan | Semver, serialization, consumer tests |

Không nên gộp nhiều bước thành một PR khó review chỉ vì tất cả đều “dọn code”. Mỗi bước nên cho thấy **chi phí nào đã giảm** và **hợp đồng nào không đổi**.

## 12. Kiểm thử trước và sau: chỉ đơn giản hóa cấu trúc

### 12.1. Test CSV với expected output từ hợp đồng

Ví dụ Vitest, giả định `renderRevenueCsv` ở mục 5 đã được import từ module báo cáo:

~~~typescript
import { describe, expect, it } from "vitest";

describe("renderRevenueCsv", () => {
  it("giữ header và thứ tự các dòng", () => {
    const result = renderRevenueCsv([
      { dayIso: "2026-12-01", totalVnd: 200_000 },
      { dayIso: "2026-12-02", totalVnd: 350_000 }
    ]);

    expect(result).toBe(
      "day,total_vnd\n" +
      "2026-12-01,200000\n" +
      "2026-12-02,350000"
    );
  });

  it("chỉ xuất header khi dữ liệu rỗng", () => {
    expect(renderRevenueCsv([])).toBe("day,total_vnd");
  });
});
~~~

Kỳ vọng được viết thành fixture **độc lập với implementation**, không gọi engine cũ để tự tạo expected. Nếu chỉ so sánh `oldEngine.export(rows, "csv") === renderRevenueCsv(rows)`, cả hai có thể sai giống nhau. Test đối chiếu cũ/mới hữu ích cho migration nhưng **không thay thế contract fixture**.

### 12.2. Test khi một lớp forwarding bị loại bỏ

Giả sử một wrapper gọi `storage.save(document)` và trả ID. Trước khi bỏ wrapper, cần xem nó có biến lỗi thành loại khác, gắn trace ID, kiểm tra quyền, retry hay thay đổi dữ liệu không. Nếu không, test nơi gọi mới phải xác nhận **cùng payload, một lần gọi, cùng kết quả và hành vi lỗi**.

Ví dụ fake đơn giản:

~~~typescript
import { expect, it, vi } from "vitest";

type Document = { content: string };
interface DocumentStorage {
  save(document: Document): Promise<string>;
}

async function publish(
  storage: DocumentStorage,
  document: Document
): Promise<string> {
  return storage.save(document);
}

it("giữ đúng payload và chỉ lưu một lần", async () => {
  const save = vi.fn(async (_document: Document) => "doc-1");
  const storage: DocumentStorage = { save };
  const document = { content: "report" };

  expect(await publish(storage, document)).toBe("doc-1");
  expect(save).toHaveBeenCalledTimes(1);
  expect(save).toHaveBeenCalledWith(document);
});
~~~

Đoạn test minh họa **hợp đồng của thao tác sau refactor**; `publish` chỉ là một nơi gọi đơn giản, không mặc nhiên phải tồn tại thành lớp/hàm public riêng. Nếu wrapper cũ đang bắt exception hoặc quản lý transaction, việc bỏ nó không bảo toàn hành vi và cần thiết kế khác.

### 12.3. Test những gì ngoài kết quả trả về?

| Hợp đồng | Cần kiểm tra khi nào? |
| --- | --- |
| **Public API và schema** | Khi đổi tên class/export, route, DTO hoặc cấu hình đã được dùng ngoài |
| **Exception và error mapping** | Khi bỏ wrapper có khả năng chuyển đổi lỗi |
| **Side effect và thứ tự** | Khi bỏ orchestrator, middleware hoặc retry layer |
| **Authorization/audit** | Khi tầng mỏng thực hiện kiểm tra quyền hoặc ghi log bắt buộc |
| **Lifecycle/DI scope** | Khi factory tạo đối tượng theo request, tenant, transaction hoặc resource |
| **Feature flag rollout** | Khi nhánh chưa bật có thể được bật ở một môi trường/consumer khác |
| **Precision/rounding** | Khi thay strategy tính tiền bằng hàm thuần hoặc chuyển data representation |

Không có lý do phải chạy mọi test cho một hàm formatter thuần; cũng không đủ an toàn khi chỉ chạy một unit test nếu đang bỏ public plugin registry.

## 13. Khi nào nên tiếp tục giữ khả năng tổng quát?

Những tình huống sau là **lý do có thể kiểm chứng**, không phải lời hứa mơ hồ:

### 13.1. Có hai biến thể hiện hữu với khác biệt thật

Một nền tảng đang xuất CSV cho finance và PDF cho khách hàng, với các quy tắc và dependency khác nhau. Có thể cần một lớp điều phối chọn output theo format; tuy nhiên cũng có thể chỉ cần hai hàm rõ tên. Số biến thể > 1 **làm abstraction đáng cân nhắc**, không tự bắt buộc pattern Strategy/Factory.

### 13.2. Public plugin API đã tồn tại

Đối tác thứ ba đã phát triển plugin theo interface mà hệ thống cam kết hỗ trợ. Dù repo chính chỉ có một implementation, interface có **consumer thật**. Bỏ nó là thay đổi hợp đồng, không còn là dọn code nội bộ.

### 13.3. Chi phí thay đổi sau này rất cao hoặc không thể phục hồi

Một schema lưu trữ, giao thức event hoặc format dữ liệu được xuất ra nhiều tổ chức có vòng đời dài. Nếu thiết kế quá cứng, migration sau này có thể rất đắt. Một ranh giới versioning tối thiểu có thể là đầu tư hợp lý **ngay trước khi phát hành**; vẫn không cần làm sẵn hàng chục biến thể chưa xác minh.

### 13.4. Có yêu cầu kiểm soát rủi ro cụ thể

Giao dịch tài chính hoặc hệ thống có yêu cầu bảo mật cao có thể cần adapter, transaction coordinator, audit boundary hoặc chính sách retry tập trung ngay từ đầu. Đây là **yêu cầu có thật**, không phải dự đoán tính năng.

### 13.5. Đã có nhu cầu thay dependency trong test hoặc runtime

Một port `Clock`, `PaymentGateway` hoặc `OrderRepository` có thể hữu ích nếu hiện tại test cần điều khiển thời gian hoặc thay nhà cung cấp hạ tầng. Nhưng trước khi tạo interface cho mọi service, nên kiểm tra các test có thực sự cần thay thế và abstraction có đúng ranh giới hay không.

## 14. Bài luyện: cân chi phí, lợi ích và mức độ chắc chắn

Với mỗi tình huống, hãy trả lời ba câu: **(1)** chi phí hiện tại là gì, **(2)** bằng chứng nào xác nhận nhu cầu mở rộng, **(3)** nên giữ, thu gọn hay trì hoãn?

### Tình huống A — Registry xuất CSV cho một ứng dụng nội bộ

Một ứng dụng kế toán chỉ xuất CSV. Registry có `csv`, `pdf`, `xlsx` trong enum; hai format sau luôn ném lỗi. Mỗi lần thêm cột CSV phải sửa test mocks của registry và factory. Không có SDK hoặc consumer ngoài.

**Gợi ý:** Ứng viên Premature Generalization mạnh. Có chi phí cấu hình, invalid states và test đã quan sát, trong khi chưa có giá trị từ biến thể tương lai. Có thể giữ hàm xuất CSV thuần, xóa đường API nội bộ cho format chưa hỗ trợ sau khi kiểm tra call site và test.

### Tình huống B — Một interface PaymentGateway, một nhà cung cấp

Use case thanh toán phụ thuộc `PaymentGateway`. Adapter duy nhất gọi SDK của nhà cung cấp; unit test dùng fake gateway để kiểm tra lỗi và idempotency.

**Gợi ý:** Interface đang bảo vệ một **dependency kỹ thuật thực**. Một implementation không đủ để kết luận tổng quát hóa sớm; có thể giữ port. Xem riêng liệu service tầng trên có logic hay chỉ làm Middle Man.

### Tình huống C — Framework plugin có kế hoạch nhưng chưa contract

Một nhóm sản phẩm đề xuất có “hàng trăm plugin trong tương lai” nhưng chưa có nhu cầu, consumer, roadmap hoặc người sở hữu cụ thể. Developer đã tạo abstract class, plugin loader, nhiều hook rỗng và một hệ thống cấu hình.

**Gợi ý:** Thiếu bằng chứng về biến thể thật; chi phí đọc hiểu và bảo trì đã xuất hiện. Thu gọn framework theo những hành vi hiện tại, giữ module boundary đơn giản. Có thể ghi một architectural decision: xem lại plugin API khi có contract/consumer rõ.

### Tình huống D — Public SDK đã có bên ngoài sử dụng

Một thư viện cung cấp `ReportExporterRegistry` cho ba đối tác bên ngoài. Repo chính chỉ có một `CsvExporter`, nhưng các đối tác đăng ký exporter qua SDK.

**Gợi ý:** Registry có giá trị **công khai đã được sử dụng**. Không xóa chỉ vì thống kê repo có một implementation. Nếu muốn thay kiến trúc, cần lộ trình versioning, deprecation và consumer migration; không thể coi là refactor nội bộ đơn giản.

### Tình huống E — Nhiều cấu hình cho một rule giảm giá

`PricingEngine` có 12 flags như `enableHolidayMode`, `useExperimentalRate`, `allowLegacyCoupons`; hiện tất cả đều mặc định false. Một số flag được điều khiển bởi release pipeline, số khác không có ai biết nguồn.

**Gợi ý:** Phân loại flag theo **rollout có thật** và **code dự phòng hoặc bỏ quên**. Không xóa flag khi chưa xác minh môi trường triển khai; có thể thu gọn flag chết sau kiểm tra config, telemetry và rủi ro rollback. Mục tiêu là giảm trạng thái không cần thiết mà không làm mất đường khôi phục đang hoạt động.

### Tình huống F — Hai chính sách chỉ tình cờ trùng phép tính

Marketing và finance đều dùng ngưỡng 500.000 VND nhưng theo hai quy tắc độc lập. Nhóm định tạo `UniversalAmountThresholdStrategy` để không còn dòng `>= 500_000` lặp lại.

**Gợi ý:** Có nguy cơ tổng quát hóa sớm và tạo abstraction sai từ **Duplicate Code bề mặt**. Giữ chính sách riêng, tên và test riêng; chỉ chia sẻ cơ chế kỹ thuật nếu hợp đồng thực sự chung.

### Tình huống G — Base class rỗng nhưng được framework yêu cầu

Một framework bắt buộc plugin kế thừa `BaseHandler` dù class này hiện không có method. Dự án phải xuất handler qua hook theo contract framework.

**Gợi ý:** Base class có thể là **nghĩa vụ tích hợp**, không phải speculative generality do nhóm tự dựng. Không xóa nếu làm runtime không nhận plugin. Có thể kiểm tra cơ chế framework hỗ trợ một interface/cấu trúc đơn giản hơn trong phiên bản đang dùng, nhưng đó là thay đổi tích hợp cần test.

### Tình huống H — Một lớp có bốn bước có ý nghĩa

`CheckoutCoordinator` gọi validate, calculate, reserve, save và sendReceipt theo thứ tự. Nó chỉ 30 dòng nhưng giữ transaction boundary, phân loại lỗi và thứ tự xử lý của use case.

**Gợi ý:** Không nên xóa chỉ vì là một lớp mỏng. Đây có thể là **orchestrator có trách nhiệm thật**. Nếu cần đơn giản hóa các dependency, phải bảo toàn transaction/error semantics và không dồn mọi thứ vào Long Method.

## 15. Mẫu ghi nhận quyết định có bằng chứng

Khi review một abstraction đáng nghi, có thể lập ghi chú ngắn:

~~~text
Chủ đề: Có nên giữ ReportExporterRegistry?

Hiện trạng:
- Chỉ hỗ trợ CSV và có một exporter thực tế.
- Enum công bố thêm PDF/XLSX nhưng runtime chưa hỗ trợ.
- Mỗi sửa CSV cần đi qua engine, registry, factory và exporter.

Nhu cầu đã xác minh:
- Chưa có consumer/plugin ngoài hoặc yêu cầu về format thứ hai.
- Chưa có hợp đồng API công khai phụ thuộc registry.

Chi phí hiện tại:
- Nhiều lớp phải đọc; setup test phải dựng registry/factory.
- Hai format được type chấp nhận nhưng không thể xử lý.

Giả thuyết và phương án:
- Thay bằng renderRevenueCsv(rows) thuần trong module reporting.
- Giữ route HTTP và shape CSV nếu các contract này đã công bố.
- Chỉ đánh giá lại strategy/plugin khi xuất hiện format thứ hai thật.

Kiểm chứng:
- Test header, thứ tự hàng, empty data và định dạng số.
- Kiểm tra call site/import/config và consumer contract.
- Review diff để bảo đảm không đổi lỗi hoặc side effect.

Điều kiện dừng:
- Không còn nơi dùng registry/hook dự phòng.
- Không tạo coupling mới giữa domain và infrastructure.
~~~

Ghi chú này không cần trở thành tài liệu dài ở mọi PR. Giá trị của nó là làm rõ **abstraction đang phục vụ ai, chi phí nào được giảm và điều kiện nào khiến quyết định phải xem lại**, thay vì chỉ nói “YAGNI nên xóa”.

## 16. Checklist khi đánh giá khả năng chưa cần

- [ ] Abstraction đang giải quyết **nhu cầu đã tồn tại** hay chỉ một tình huống giả định?
- [ ] Có **người sở hữu, consumer, hợp đồng, roadmap có cam kết** hoặc yêu cầu tuân thủ cho khả năng mở rộng không?
- [ ] Nếu bỏ tầng này, tôi mất **điều gì có giá trị**: invariant, auth, transaction, port, compatibility hay chỉ một forwarding call?
- [ ] Tôi đã ước lượng **chi phí đọc hiểu** bằng cách lần theo một use case thực, thay vì chỉ đếm số class?
- [ ] Tôi có bằng chứng về **chi phí sửa đổi**: diff, test setup, config, lỗi bỏ sót hoặc số điểm phải cập nhật?
- [ ] Có các **flag, hook, variant, factory hoặc nhánh lỗi** chưa có consumer thực tế không?
- [ ] Có quan sát được lợi ích hiện tại của abstraction như cô lập vendor, phiên bản API hay test substitution không?
- [ ] Đã kiểm tra consumer ngoài repository, reflection, dynamic imports và plugin contract nếu có?
- [ ] Phương án đơn giản hơn có giữ **cùng giá trị trả về, lỗi, thứ tự side effect và hợp đồng công khai** không?
- [ ] Khi inline/collapse, có nguy cơ tạo **Long Method, Large Class, Duplicate Code hoặc coupling** mới không?
- [ ] Đã xem xét chi phí **đưa abstraction vào sau** nếu xuất hiện nhu cầu thật chưa?
- [ ] Quyết định có ghi rõ **giả định và điều kiện đánh giá lại** không?

**Điều cần nhớ:** Tổng quát hóa sớm không sai vì code có interface hay nhiều lớp; nó đáng lo khi **chi phí đọc hiểu và bảo trì đã đến trước, còn lợi ích của khả năng mở rộng vẫn chưa được chứng minh**. Hãy đo các tác động đang có, tìm bằng chứng về consumer và yêu cầu thật, bảo vệ ranh giới kiến trúc cần thiết rồi đơn giản hóa ở mức phù hợp. Thiết kế tốt không cố dự đoán mọi tương lai: nó làm **nhu cầu hiện tại rõ và an toàn**, đồng thời để lại khả năng thay đổi khi tương lai thực sự xuất hiện.
