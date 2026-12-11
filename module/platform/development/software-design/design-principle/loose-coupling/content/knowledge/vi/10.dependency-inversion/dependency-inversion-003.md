# Đưa hợp đồng về phía bên sử dụng khi phù hợp

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao hợp đồng cộng tác đôi khi nên được định nghĩa và sở hữu bởi module sử dụng khả năng.
- Phân biệt interface do provider công bố với port do consumer định nghĩa theo nhu cầu của mình.
- Áp dụng Dependency Inversion Principle để hướng phụ thuộc mã nguồn vào hợp đồng ổn định.
- Thiết kế adapter chuyển đổi từ API hoặc mô hình của provider sang hợp đồng của consumer.
- Đánh giá khi nào nên đặt hợp đồng ở phía consumer, khi nào nên dùng hợp đồng chung hoặc hợp đồng do provider sở hữu.
- Kiểm thử consumer và adapter để bảo đảm hai phía hiểu cùng một ngữ nghĩa.

## 1. Vì sao vị trí sở hữu hợp đồng lại quan trọng?

Khi một module cần sử dụng khả năng của module khác, nó phải biết cách yêu cầu khả năng đó. Cách đơn giản là import lớp hoặc interface do provider công bố. Cách này có thể phù hợp nếu provider sở hữu một API ổn định, được nhiều bên sử dụng theo cùng một ngữ nghĩa.

Tuy nhiên, một API do provider thiết kế thường phản ánh mô hình và nhu cầu nội bộ của provider. Consumer có thể chỉ cần một phần nhỏ trong API đó, hoặc cần một cách diễn đạt khác phù hợp với công việc của mình. Nếu consumer phụ thuộc trực tiếp vào interface rộng, DTO hoặc entity của provider, thay đổi bên trong provider có thể lan sang consumer dù công việc của consumer không thay đổi.

**Đưa hợp đồng về phía bên sử dụng** nghĩa là consumer định nghĩa một abstraction mô tả khả năng mà chính nó cần. Provider hoặc adapter ở ranh giới sẽ thực hiện hợp đồng đó bằng cách sử dụng API, SDK hoặc mô hình nội bộ của provider.

Ví dụ, module báo cáo chỉ cần đọc các hóa đơn đã phát hành trong một khoảng thời gian. Module thanh toán có thể cung cấp một repository tổng quát với nhiều thao tác và kiểu dữ liệu riêng. Thay vì để module báo cáo phụ thuộc trực tiếp vào repository đó, module báo cáo có thể định nghĩa một port nhỏ mang tên InvoiceReportSource. Adapter sẽ truy vấn module thanh toán và chuyển kết quả về kiểu mà báo cáo cần.

Hợp đồng nằm ở phía consumer vì consumer là bên biết rõ mục đích sử dụng và dữ liệu cần thiết. Provider vẫn giữ quyền sở hữu cách truy cập dữ liệu, nhưng không quyết định cấu trúc nội bộ mà consumer phải phụ thuộc vào.

## 2. Liên hệ với Dependency Inversion Principle

Dependency Inversion Principle (DIP) là nguyên tắc trong SOLID, tập trung vào hướng phụ thuộc giữa chính sách cấp cao và chi tiết cấp thấp:

- Module cấp cao chứa quy tắc hoặc chính sách quan trọng không nên phụ thuộc trực tiếp vào module cấp thấp chứa chi tiết triển khai.
- Cả hai phía nên phụ thuộc vào abstraction phù hợp.
- Abstraction không nên phụ thuộc vào chi tiết; chi tiết nên hiện thực abstraction.

Đặt hợp đồng ở phía consumer là một cách áp dụng DIP. Consumer định nghĩa khả năng cần dùng; adapter ở phía ngoài phụ thuộc vào hợp đồng đó và chuyển tiếp yêu cầu đến provider cụ thể.

Hãy phân biệt ba khái niệm:

| Khái niệm | Câu hỏi được giải quyết | Vai trò |
| --- | --- | --- |
| DIP | Mã nguồn nên phụ thuộc theo hướng nào? | Định hướng dependency giữa chính sách và chi tiết. |
| Consumer-owned contract / port | Ai định nghĩa abstraction và nó mô tả nhu cầu nào? | Consumer sở hữu hợp đồng theo công việc của mình. |
| Dependency Injection (DI) | Triển khai cụ thể được cung cấp vào đâu? | Composition root hoặc container lắp ghép adapter vào consumer. |

DI có thể cung cấp một implementation cho constructor, nhưng điều đó không tự động chứng minh DIP đã được áp dụng. Nếu consumer vẫn import một interface rộng hoặc kiểu dữ liệu đặc thù của provider, phụ thuộc vẫn có thể hướng về phía provider. Cần xem cả nơi định nghĩa hợp đồng, kiểu dữ liệu trong chữ ký và hướng import giữa các module.

## 3. Provider-owned interface và consumer-owned port

Hai cách đặt hợp đồng có thể đều hợp lý, tùy vào mục đích và quyền sở hữu.

### 3.1. Hợp đồng do provider công bố

Provider định nghĩa interface dựa trên khả năng mà nó cung cấp:

~~~ts
// Module Billing công bố API repository của mình.
export interface BillingInvoiceRepository {
  findById(id: string): Promise<BillingInvoice>;
  findAll(filter: BillingInvoiceFilter): Promise<BillingInvoice[]>;
  save(invoice: BillingInvoice): Promise<void>;
  delete(id: string): Promise<void>;
}
~~~

Consumer báo cáo có thể import interface và kiểu dữ liệu này:

~~~ts
import type {
  BillingInvoiceRepository,
  BillingInvoiceFilter,
} from "../billing/BillingInvoiceRepository";

class ReportingService {
  constructor(private readonly invoices: BillingInvoiceRepository) {}

  async buildReport(filter: BillingInvoiceFilter) {
    const invoices = await this.invoices.findAll(filter);
    // Tạo báo cáo từ mô hình BillingInvoice.
  }
}
~~~

Cách làm này đơn giản, nhưng module báo cáo phụ thuộc vào tên, cấu trúc và phạm vi API của Billing. Nếu Billing đổi BillingInvoice thành một mô hình khác, đổi cách lọc hoặc tách repository, báo cáo có thể phải thay đổi theo.

Ngoài ra, consumer đang nhận một hợp đồng rộng hơn nhu cầu thực tế: nó có thể nhìn thấy thao tác lưu hoặc xóa dù chỉ cần đọc dữ liệu để báo cáo. Điều này làm tăng bề mặt phụ thuộc và khiến việc kiểm thử cần mô phỏng nhiều khả năng hơn.

### 3.2. Hợp đồng do consumer định nghĩa

Module báo cáo có thể định nghĩa đúng khả năng nó cần:

~~~ts
// Module Reporting sở hữu port này.
export type InvoiceReportRow = {
  invoiceId: string;
  customerId: string;
  issuedAt: Date;
  totalMinorUnits: bigint;
  currency: string;
};

export type IssuedAtRange = {
  fromInclusive: Date;
  toExclusive: Date;
};

export interface InvoiceReportSource {
  findIssuedBetween(range: IssuedAtRange): Promise<InvoiceReportRow[]>;
}
~~~

ReportingService chỉ phụ thuộc vào port và kiểu dữ liệu mà nó sở hữu:

~~~ts
class ReportingService {
  constructor(private readonly source: InvoiceReportSource) {}

  async buildMonthlyReport(range: IssuedAtRange) {
    const rows = await this.source.findIssuedBetween(range);
    return summarizeInvoices(rows);
  }
}
~~~

Module Billing hoặc adapter tích hợp có thể hiện thực port:

~~~ts
class BillingInvoiceReportAdapter implements InvoiceReportSource {
  constructor(private readonly billing: BillingInvoiceRepository) {}

  async findIssuedBetween(
    range: IssuedAtRange,
  ): Promise<InvoiceReportRow[]> {
    const invoices = await this.billing.findAll({
      issuedFrom: range.fromInclusive,
      issuedBefore: range.toExclusive,
      status: "ISSUED",
    });

    return invoices.map((invoice) => ({
      invoiceId: invoice.id,
      customerId: invoice.customer.id,
      issuedAt: invoice.issueDate,
      totalMinorUnits: invoice.total.minorUnits,
      currency: invoice.total.currency,
    }));
  }
}
~~~

Adapter hiểu cả hai mô hình: API của Billing và hợp đồng của Reporting. Nếu Billing đổi cách lưu hóa đơn hoặc thay tên trường nội bộ, adapter có thể được cập nhật để tiếp tục cung cấp cùng một InvoiceReportSource.

### 3.3. Hướng phụ thuộc

~~~mermaid
flowchart LR
    subgraph Consumer["Module Reporting"]
        S[ReportingService]
        P[InvoiceReportSource<br/>port do consumer sở hữu]
        S --> P
    end
    subgraph Boundary["Adapter / integration"]
        A[BillingInvoiceReportAdapter]
        A -. implements .-> P
    end
    subgraph Provider["Module Billing"]
        R[BillingInvoiceRepository]
        A --> R
    end
    C[Composition root] --> S
    C --> A
~~~

Ở mức mã nguồn, ReportingService chỉ cần biết port do Reporting định nghĩa. Adapter phụ thuộc vào port đó và API Billing. Composition root lắp ghép các đối tượng. Runtime vẫn có lời gọi đến Billing, nhưng mã nghiệp vụ của consumer không bị buộc phải hiểu cấu trúc provider.

## 4. Vì sao consumer thường là bên phù hợp để định nghĩa port?

Consumer biết rõ mục đích sử dụng, dữ liệu tối thiểu và những cam kết mà nó cần. Điều này giúp port phản ánh một khả năng có ý nghĩa thay vì sao chép API tổng quát của provider.

### 4.1. Port diễn đạt nhu cầu, không phản chiếu implementation

Tên phương thức nên nói lên điều consumer muốn làm. Ví dụ:

- InvoiceReportSource.findIssuedBetween() diễn đạt việc lấy dữ liệu hóa đơn đã phát hành trong khoảng thời gian.
- FraudSignalReader.loadSignalsFor() diễn đạt việc lấy tín hiệu cần thiết để đánh giá một giao dịch.
- CustomerContactLookup.findPreferredContact() diễn đạt việc tìm kênh liên hệ phù hợp.

Các tên này không làm lộ câu truy vấn SQL, tên bảng, endpoint của nhà cung cấp hoặc tên phương thức SDK.

Ngược lại, một port như executeQuery(sql: string) hoặc callProviderEndpoint(path: string) có thể chỉ chuyển chi tiết triển khai sang một interface khác. Consumer vẫn phải biết quá nhiều về cách provider hoạt động.

### 4.2. Port nhỏ giúp giới hạn quyền phụ thuộc

Consumer chỉ nên nhìn thấy các thao tác cần thiết cho trách nhiệm của nó. Module báo cáo thường chỉ cần đọc, không cần lưu hoặc xóa hóa đơn. Port đọc riêng làm rõ giới hạn này và giảm khả năng consumer vô tình thực hiện thao tác ngoài trách nhiệm.

Điều đó cũng giúp fake trong unit test nhỏ hơn. Một test báo cáo chỉ cần cung cấp một InvoiceReportSource trả về vài dòng dữ liệu mẫu; nó không phải mô phỏng toàn bộ repository của Billing.

### 4.3. Consumer kiểm soát ngữ nghĩa mà nó dựa vào

Giả sử báo cáo yêu cầu khoảng thời gian có đầu mút bắt đầu được tính và đầu mút kết thúc không được tính. Hợp đồng có thể dùng tên fromInclusive và toExclusive để làm rõ ngữ nghĩa. Adapter phải chuyển đổi truy vấn provider sao cho đúng quy tắc đó.

Nếu provider chỉ có API lọc theo ngày với hai đầu mút bao gồm, adapter chịu trách nhiệm chuyển đổi chính xác. Consumer không cần biết chi tiết khác biệt này.

## 5. Thiết kế port theo nhu cầu thực tế

Một port tốt không chỉ có ít phương thức. Nó cần thể hiện đúng công việc, dữ liệu và hành vi mà consumer cần.

### 5.1. Xác định use case trước khi viết interface

Hãy mô tả tác vụ của consumer bằng ngôn ngữ nghiệp vụ:

> Module báo cáo cần lấy các hóa đơn đã phát hành trong một khoảng thời gian để tổng hợp doanh thu theo khách hàng.

Từ mô tả này, xác định:

- Consumer cần hóa đơn đã phát hành, không phải mọi hóa đơn.
- Cần khoảng thời gian với quy tắc biên rõ ràng.
- Cần mã khách hàng, thời điểm phát hành, số tiền và currency.
- Không cần thông tin thanh toán thẻ, lịch sử thao tác nội bộ hoặc cấu trúc entity của Billing.
- Có thể cần phân trang nếu số hóa đơn lớn.

Port có thể được thiết kế sau khi đã hiểu những điều này. Tránh bắt đầu bằng cách sao chép tất cả phương thức của provider rồi xóa dần những phương thức không dùng.

### 5.2. Chọn kiểu dữ liệu do consumer sở hữu

Nếu port dùng trực tiếp BillingInvoice hoặc BillingInvoiceFilter, consumer vẫn phụ thuộc vào mô hình của provider. Hãy cân nhắc định nghĩa kiểu dữ liệu riêng khi hai mô hình có mục đích hoặc vòng đời khác nhau.

Kiểu dữ liệu của port không nhất thiết phải là domain entity đầy đủ. Một projection nhỏ hoặc read model có thể phù hợp hơn nếu consumer chỉ cần dữ liệu phục vụ truy vấn và tổng hợp.

Tuy nhiên, tránh tạo một bản sao đầy đủ của provider chỉ để đổi tên trường. Kiểu dữ liệu mới cần phản ánh một khái niệm hoặc nhu cầu riêng của consumer.

### 5.3. Xác định ngữ nghĩa và lỗi

Port cần làm rõ:

- Kết quả rỗng có nghĩa là không có dữ liệu hay là dữ liệu chưa sẵn sàng?
- Nếu khoảng thời gian không hợp lệ, consumer hay adapter chịu trách nhiệm từ chối?
- Dữ liệu trả về có được sắp xếp không? Nếu có, thứ tự nào được cam kết?
- Kết quả có thể bị phân trang hoặc giới hạn số lượng không?
- Lỗi tạm thời, lỗi xác thực và lỗi nghiệp vụ được biểu diễn thế nào?
- Thao tác có thể retry an toàn không?

Ví dụ, nếu báo cáo yêu cầu dữ liệu nhất quán tại một thời điểm, port có thể cần một snapshot hoặc mốc dữ liệu. Nếu chỉ cần dữ liệu gần nhất và chấp nhận eventual consistency, hợp đồng nên thể hiện giới hạn đó. Không nên để mức nhất quán trở thành giả định ẩn trong adapter.

### 5.4. Không đưa chi tiết kỹ thuật không cần thiết vào port

Consumer thường không cần biết:

- Tên bảng, câu SQL hoặc tên collection.
- Tên bucket hoặc object key.
- Tên lớp SDK của provider.
- Cấu trúc entity ORM.
- Cơ chế retry nội bộ nếu nó không ảnh hưởng đến ngữ nghĩa quan sát được.

Nếu timeout hoặc retry ảnh hưởng đến kết quả mà consumer phải xử lý, hãy diễn đạt cam kết ở mức phù hợp, chẳng hạn lỗi tạm thời hoặc giới hạn thời gian phản hồi. Port không nên trở thành nơi công bố toàn bộ cấu hình vận hành của provider.

## 6. Adapter là nơi chuyển đổi giữa hai hợp đồng

Consumer-owned port không bắt provider phải biết về cấu trúc nội bộ của consumer. Adapter ở ranh giới thực hiện việc chuyển đổi.

Adapter có thể chịu trách nhiệm:

1. Chuyển tham số của consumer thành query, request hoặc lệnh của provider.
2. Ánh xạ DTO hoặc entity của provider sang kiểu do consumer sở hữu.
3. Chuyển lỗi đặc thù thành lỗi có ý nghĩa theo hợp đồng của consumer.
4. Chuyển đổi đơn vị, timezone, trạng thái hoặc quy tắc phân trang.
5. Áp dụng xác thực, timeout và quan sát vận hành phù hợp.

Ví dụ, Billing trả trạng thái hóa đơn là ISSUED, VOIDED hoặc DRAFT, trong khi báo cáo chỉ cần những hóa đơn đã phát hành. Adapter có thể lọc trạng thái ISSUED và chuyển các trường cần thiết thành InvoiceReportRow. Consumer không cần kiểm tra mã trạng thái riêng của Billing.

Adapter nên nằm ở module tích hợp hoặc composition layer có thể phụ thuộc vào cả consumer port và provider API. Tránh đặt adapter bên trong consumer nếu điều đó buộc consumer import ngược provider và tạo vòng phụ thuộc.

## 7. Lắp ghép bằng Dependency Injection

Khi port được consumer định nghĩa, một điểm lắp ghép cần chọn implementation phù hợp. Điểm này thường là composition root: nơi khởi tạo ứng dụng, cấu hình container hoặc module bootstrap.

~~~ts
const billingRepository = createBillingInvoiceRepository(configuration);
const reportSource = new BillingInvoiceReportAdapter(billingRepository);
const reportingService = new ReportingService(reportSource);
~~~

Trong kiểm thử, có thể thay adapter bằng fake:

~~~ts
class InMemoryInvoiceReportSource implements InvoiceReportSource {
  constructor(private readonly rows: InvoiceReportRow[]) {}

  async findIssuedBetween(
    range: IssuedAtRange,
  ): Promise<InvoiceReportRow[]> {
    return this.rows.filter(
      (row) =>
        row.issuedAt >= range.fromInclusive &&
        row.issuedAt < range.toExclusive,
    );
  }
}

const source = new InMemoryInvoiceReportSource(sampleRows);
const reporting = new ReportingService(source);
~~~

ReportingService không cần biết dữ liệu đến từ memory, database hay API của Billing. Nó chỉ dựa vào hợp đồng. Fake giúp kiểm thử quy tắc báo cáo độc lập, còn adapter cần được kiểm thử riêng để xác minh việc chuyển đổi provider.

## 8. Khi nào không nên đưa hợp đồng về phía consumer?

Consumer-owned contract hữu ích khi consumer có nhu cầu riêng hoặc cần cô lập khỏi provider. Tuy nhiên, không phải mọi interface đều nên được định nghĩa lại ở từng consumer.

### 8.1. Có một hợp đồng công khai được nhiều bên cùng sở hữu

Nếu nhiều consumer cần cùng một capability với cùng ngữ nghĩa, một hợp đồng chung có thể hợp lý. Ví dụ, một thư viện domain dùng chung có thể định nghĩa kiểu Money hoặc một giao thức sự kiện đã được nhiều nhóm thống nhất.

Trong trường hợp này, cần có chủ sở hữu rõ ràng, chính sách tương thích và quy trình thay đổi. Không nên tạo nhiều bản sao gần giống nhau chỉ để mỗi consumer có một interface riêng.

### 8.2. Provider sở hữu một API ổn định có chủ đích

Một provider có thể cung cấp API công khai được thiết kế để consumer sử dụng trực tiếp, có tài liệu, phiên bản và cam kết tương thích. Nếu consumer cần đúng capability đó, việc dùng hợp đồng của provider có thể đơn giản và hợp lý.

Không cần thêm adapter và port nếu chúng chỉ chuyển tiếp mọi phương thức, kiểu dữ liệu và lỗi mà không tạo ra ranh giới có ý nghĩa.

### 8.3. Consumer thực sự cần cùng ngữ nghĩa với provider

Nếu consumer cần gần như toàn bộ khả năng của provider và cả hai chia sẻ cùng một mô hình nghiệp vụ, việc định nghĩa một interface riêng có thể tạo trùng lặp và tăng chi phí đồng bộ. Cần xem xét quyền sở hữu và vòng đời của hợp đồng trước khi tách.

### 8.4. Hợp đồng phía consumer làm lộ ngược nhu cầu nội bộ

Nếu port chứa hàng chục tham số rất đặc thù, phản ánh cấu trúc của một truy vấn hiện tại hoặc yêu cầu provider phải thực hiện đúng từng bước nội bộ của consumer, abstraction có thể đang đặt sai mức. Hãy xem consumer thực sự cần một kết quả nghiệp vụ hay đang mô tả cách nó muốn provider triển khai.

## 9. Những sai lầm thường gặp

**Sao chép toàn bộ interface của provider.** Consumer-owned port chỉ đổi tên nhưng vẫn giữ mọi thao tác và kiểu dữ liệu của provider. Ranh giới chưa thực sự giảm phụ thuộc. Hãy định nghĩa lại theo capability và dữ liệu tối thiểu mà consumer cần.

**Tạo một port cho mỗi phương thức mà không có lý do.** Quá nhiều interface nhỏ có thể làm việc lần theo luồng xử lý khó khăn. Nhóm các thao tác theo một vai trò có ý nghĩa và chỉ tách khi chúng có nhu cầu hoặc vòng đời khác nhau.

**Để consumer import kiểu provider trong chữ ký port.** Dù interface nằm trong module consumer, kiểu BillingInvoice hoặc SDK error vẫn kéo phụ thuộc provider vào consumer. Hãy dùng kiểu do consumer sở hữu và ánh xạ ở adapter khi cần.

**Đưa logic nghiệp vụ của consumer vào adapter.** Adapter nên chuyển đổi giao thức và mô hình. Quy tắc báo cáo, tính đủ điều kiện hoặc quyết định nghiệp vụ vẫn thuộc consumer hoặc domain sở hữu quy tắc đó.

**Để provider phụ thuộc ngược vào consumer.** Nếu module Billing import InvoiceReportSource từ Reporting để triển khai, hai module có thể tạo vòng phụ thuộc. Đặt adapter ở một module tích hợp hoặc composition layer có thể nhìn thấy cả hai hợp đồng.

**Dùng port như một lớp chuyển tiếp vô nghĩa.** Nếu mọi phương thức chỉ gọi thẳng provider với cùng tham số và kiểu trả về, hãy hỏi ranh giới đó bảo vệ quyết định nào. Có thể provider API đã đủ ổn định để sử dụng trực tiếp.

**Không xác định ngữ nghĩa của hợp đồng.** Một port có phương thức findIssuedBetween nhưng không nói rõ đầu mút khoảng thời gian, thứ tự, phân trang hoặc lỗi sẽ khiến mỗi adapter hiểu khác nhau.

## 10. Kiểm thử hợp đồng ở cả hai phía

Đưa hợp đồng về phía consumer giúp test consumer độc lập, nhưng vẫn cần chứng minh adapter thực hiện đúng hợp đồng.

| Loại kiểm thử | Điều cần xác minh | Ví dụ |
| --- | --- | --- |
| Consumer unit test | Logic consumer chỉ dựa vào port và xử lý kết quả đúng. | ReportingService tổng hợp đúng doanh thu từ InvoiceReportRow giả. |
| Port contract test | Một implementation đáp ứng ngữ nghĩa công khai của port. | Kết quả chỉ chứa hóa đơn trong khoảng từ inclusive đến to exclusive. |
| Adapter test | Chuyển đổi request, response, lỗi và kiểu dữ liệu chính xác. | BillingInvoiceReportAdapter lọc ISSUED và ánh xạ tổng tiền đúng đơn vị. |
| Integration test | Adapter kết nối đúng với provider hoặc môi trường tương thích. | Truy vấn Billing trả dữ liệu và trạng thái theo hợp đồng thực tế. |
| Composition test | Đúng adapter được lắp ghép cho môi trường. | Production dùng Billing adapter, test dùng fake. |

Có thể xây dựng một bộ test dùng chung cho mọi implementation của InvoiceReportSource. Mỗi adapter chạy cùng bộ test đó để xác minh hành vi. Cách này đặc biệt hữu ích khi một consumer có nhiều nguồn dữ liệu hoặc khi provider được thay thế theo môi trường.

Consumer unit test không chứng minh provider thật tương thích; adapter unit test cũng không chứng minh kết nối thật hoạt động. Hãy chọn mức kiểm thử theo rủi ro ở từng ranh giới.

## 11. Kịch bản thay đổi: thay provider dữ liệu báo cáo

Giả sử ReportingService đang phụ thuộc vào BillingInvoiceRepository và kiểu BillingInvoice. Nhóm muốn chuyển nguồn dữ liệu sang một dịch vụ hóa đơn mới vì Billing sẽ tách phần lưu trữ.

Nếu consumer dùng trực tiếp API provider, có thể phải sửa:

- ReportingService để dùng repository mới.
- Bộ lọc và kiểu dữ liệu hóa đơn.
- Cách diễn giải trạng thái và tổng tiền.
- Unit test và fixture phụ thuộc vào entity Billing.
- Mã xử lý lỗi đặc thù của provider cũ.

Nếu Reporting sở hữu InvoiceReportSource, thay đổi có thể được giới hạn ở adapter:

1. Tạo NewInvoiceReportAdapter hiện thực cùng port.
2. Ánh xạ schema và trạng thái của provider mới thành InvoiceReportRow.
3. Chạy contract test chung trên adapter mới.
4. Thay cấu hình lắp ghép tại composition root.
5. Chạy integration test và một luồng báo cáo thực tế.

Nếu ngữ nghĩa của provider mới khác, chẳng hạn thời điểm phát hành được ghi theo timezone khác hoặc số tiền được biểu diễn theo đơn vị khác, adapter phải chuyển đổi hoặc hợp đồng cần được xem xét lại. Không thể coi hai implementation là thay thế được chỉ vì chúng có cùng chữ ký phương thức.

Kịch bản này cho thấy giá trị của consumer-owned port: consumer giữ hợp đồng ổn định theo nhu cầu của mình, trong khi adapter hấp thụ khác biệt giữa các provider.

## 12. Quy trình quyết định vị trí của hợp đồng

Khi thiết kế một phụ thuộc mới, có thể đi theo các bước:

1. **Xác định consumer và công việc:** module nào cần khả năng này và nó muốn hoàn thành việc gì?
2. **Xác định provider:** khả năng hiện được cung cấp bởi module, dịch vụ hoặc thư viện nào?
3. **Đánh giá sự khác biệt về ngữ nghĩa:** consumer cần toàn bộ API provider hay chỉ một tập thao tác nhỏ?
4. **Xem xét quyền sở hữu:** ai quyết định thay đổi hợp đồng và ai chịu trách nhiệm về tương thích?
5. **Chọn nơi định nghĩa:** đặt port ở consumer khi nó mô tả nhu cầu riêng; dùng hợp đồng chung khi nhiều bên thực sự chia sẻ cùng ngữ nghĩa; dùng provider API khi đó là hợp đồng công khai phù hợp.
6. **Định nghĩa kiểu dữ liệu của hợp đồng:** tránh để lộ entity, DTO hoặc exception đặc thù của provider nếu consumer không cần chúng.
7. **Tạo adapter:** chuyển đổi giữa hợp đồng consumer và API provider, giữ quy tắc nghiệp vụ ở đúng module sở hữu.
8. **Lắp ghép tại composition root:** truyền implementation vào consumer bằng DI.
9. **Kiểm thử cả hai phía:** test consumer bằng fake, test adapter theo contract và kiểm tra tích hợp cần thiết.
10. **Thử một thay đổi:** thay provider hoặc mô hình nội bộ và quan sát liệu consumer có thể giữ nguyên hay không.

## 13. Checklist review

- Hợp đồng có diễn đạt nhu cầu thực tế của consumer không?
- Consumer có phụ thuộc vào entity, DTO, exception hoặc SDK của provider không?
- Port có nhỏ và tập trung vào một vai trò có ý nghĩa không?
- Kiểu dữ liệu và ngữ nghĩa có do bên sở hữu hợp đồng kiểm soát không?
- Adapter có chịu trách nhiệm chuyển đổi giữa hai mô hình không?
- Adapter có nằm ở vị trí tránh vòng phụ thuộc giữa consumer và provider không?
- Hợp đồng đã nói rõ kết quả, lỗi, khoảng thời gian, phân trang và tính nhất quán cần thiết chưa?
- Composition root có lắp ghép implementation rõ ràng không?
- Có consumer test, contract test và integration test phù hợp không?
- Có lý do thực tế để đặt port ở consumer, hay interface chỉ tạo thêm một tầng chuyển tiếp?
- Khi provider thay đổi, có thể giới hạn tác động trong adapter và cấu hình không?

Đưa hợp đồng về phía bên sử dụng phù hợp khi consumer có nhu cầu riêng và cần bảo vệ mình khỏi mô hình hoặc nhịp thay đổi của provider. Port do consumer sở hữu diễn đạt khả năng cần dùng; adapter chuyển đổi sang triển khai cụ thể; composition root lắp ghép hai phía. Khi chọn đúng nơi sở hữu và kiểm thử ngữ nghĩa của hợp đồng, hệ thống có thể thay provider hoặc thay đổi chi tiết triển khai mà ít làm xáo trộn logic của consumer.
