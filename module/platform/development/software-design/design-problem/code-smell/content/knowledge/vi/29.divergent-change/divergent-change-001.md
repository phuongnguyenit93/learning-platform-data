# Nhận diện lớp đổi vì nhiều nguyên nhân độc lập (Divergent Change)

Một class có thể có nhiều phương thức nhưng vẫn dễ bảo trì nếu chúng cùng phục vụ **một trách nhiệm ổn định**. Ngược lại, một class không quá dài vẫn có thể trở thành điểm rủi ro nếu nó phải sửa vì những yêu cầu không liên quan: thay đổi luật thuế, đổi mẫu hóa đơn, chuyển nhà cung cấp email và thay schema database.

Đó là dấu hiệu của **Divergent Change**: một module hoặc class có nhiều trục thay đổi độc lập, nên những nhóm yêu cầu khác nhau đều buộc phải sửa cùng một nơi. Câu hỏi chẩn đoán không phải “class có bao nhiêu method?” mà là **“có bao nhiêu loại lý do độc lập khiến class này phải đổi?”**

Bài học thuộc chương **Nhiều lý do thay đổi** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Trong phạm vi nhận diện code smell như **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, ta sẽ kiểm tra dấu hiệu bằng ngữ cảnh sử dụng, test, lịch sử thay đổi và chỉ số; sau đó chọn kỹ thuật refactoring phù hợp thay vì tách class theo số dòng một cách máy móc.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích Divergent Change và nhận ra một class đang phục vụ nhiều **trục thay đổi độc lập**.
- Phân biệt Divergent Change với **Shotgun Surgery**, **Large Class**, **Long Method**, **Duplicate Code** và **Feature Envy**.
- Dùng ticket, commit history, caller, test và change coupling để xác định nguyên nhân class thường xuyên bị sửa.
- Phân biệt nhiều phương thức cùng phục vụ một trách nhiệm với nhiều nhóm phương thức phục vụ các chính sách khác nhau.
- Chọn **Extract Class**, **Move Method**, **Extract Function**, **Introduce Parameter Object**, **Replace Conditional with Polymorphism** hoặc giữ nguyên tùy bằng chứng.
- Thiết kế ranh giới giữa domain policy, application orchestration, persistence, rendering và notification.
- Bảo toàn hành vi, thứ tự side effect, transaction, retry, idempotency, API contract và dữ liệu lịch sử khi refactor.
- Viết characterization tests và tests theo từng lý do thay đổi, rồi đánh giá hiệu quả bằng bằng chứng thay vì chỉ số dòng code.

## 2. Divergent Change là gì?

Một class có Divergent Change khi **nhiều loại yêu cầu khác nhau cùng buộc class ấy thay đổi**, dù các yêu cầu không thuộc cùng một trách nhiệm.

Ví dụ, một OrderLifecycleService có thể bị sửa vì:

1. Luật thuế thay đổi theo quốc gia.
2. Bộ phận thương hiệu đổi bố cục PDF hóa đơn.
3. Hạ tầng chuyển từ PostgreSQL sang một persistence adapter khác.
4. Nhà cung cấp email đổi API.
5. Chính sách nghiệp vụ thay đổi thời điểm cho phép hoàn tất đơn.

Năm loại thay đổi này có thể xuất hiện trong cùng một luồng đặt hàng, nhưng **không cùng owner, nhịp thay đổi, dữ liệu và lý do kiểm thử**.

### 2.1. Dấu hiệu dễ nhận thấy

- Một class được nhiều nhóm sửa vì những ticket không liên quan.
- Thay đổi về schema email lại khiến test tính thuế lỗi.
- Thay đổi định dạng hóa đơn phải mở file đang chứa logic hoàn tiền.
- Một method phải biết nhiều loại dependency chỉ để xử lý một use case.
- Nhiều test của các trách nhiệm khác nhau đều phải sửa khi một thay đổi cục bộ.
- Một class có nhiều nhánh theo loại quốc gia, loại output, loại persistence hoặc loại notification.
- Reviewer khó trả lời “ai sở hữu class này?” vì class đang gom nhiều chính sách.

Một dấu hiệu đơn lẻ chưa đủ kết luận. Ví dụ một class điều phối workflow có thể cần gọi repository, payment và notification. Điều đó không tự là smell nếu **trách nhiệm duy nhất của nó là điều phối quy trình** và các dependency được tách qua contract ổn định.

### 2.2. Định nghĩa bằng lý do thay đổi

Hãy hoàn thành câu:

> “Class này cần thay đổi khi ______.”

Nếu câu trả lời tự nhiên có nhiều vế không liên quan, như “khi luật thuế đổi, khi mẫu PDF đổi, khi database đổi, khi nhà cung cấp email đổi”, đó là bằng chứng cần điều tra.

Ngược lại:

> “Class này cần thay đổi khi quy tắc vòng đời đơn hàng đổi.”

có thể là một lý do thay đổi đủ gắn kết, ngay cả khi class có nhiều phương thức cho các trạng thái khác nhau.

## 3. Tình huống xuyên suốt: OrderLifecycleService ôm nhiều chính sách

Giả sử một ứng dụng thương mại điện tử có service sau. Đây là ví dụ giản lược để học, không đại diện cho một hệ thống thanh toán production.

~~~typescript
type Order = {
  id: string;
  countryCode: string;
  subtotalVnd: number;
  taxVnd: number;
  status: "DRAFT" | "CONFIRMED" | "COMPLETED";
  customerEmail: string;
};

interface OrderDatabase {
  save(order: Order): Promise<void>;
}

interface EmailClient {
  send(input: {
    to: string;
    subject: string;
    body: string;
  }): Promise<void>;
}

interface PdfLibrary {
  render(input: {
    title: string;
    rows: ReadonlyArray<{
      label: string;
      amountVnd: number;
    }>;
  }): Promise<Uint8Array>;
}

class OrderLifecycleServiceBefore {
  constructor(
    private readonly database: OrderDatabase,
    private readonly email: EmailClient,
    private readonly pdf: PdfLibrary
  ) {}

  calculateTax(order: Order): number {
    if (order.countryCode === "VN") {
      return Math.round(order.subtotalVnd * 0.1);
    }

    if (order.countryCode === "SG") {
      return Math.round(order.subtotalVnd * 0.09);
    }

    throw new Error("Unsupported tax country");
  }

  async complete(order: Order): Promise<Uint8Array> {
    if (order.status !== "CONFIRMED") {
      throw new Error("Order is not confirmed");
    }

    order.taxVnd = this.calculateTax(order);
    order.status = "COMPLETED";
    await this.database.save(order);

    const invoice = await this.pdf.render({
      title: "INVOICE " + order.id,
      rows: [
        { label: "Subtotal", amountVnd: order.subtotalVnd },
        { label: "Tax", amountVnd: order.taxVnd }
      ]
    });

    await this.email.send({
      to: order.customerEmail,
      subject: "Your order is complete",
      body: "Order " + order.id + " has been completed."
    });

    return invoice;
  }
}
~~~

Một class này biết:

- Quy tắc thuế theo quốc gia.
- Điều kiện chuyển trạng thái đơn.
- Cách ghi order xuống database.
- Cấu trúc nội dung hóa đơn.
- Thư viện PDF.
- API gửi email và nội dung thông báo.

Những phần trên có thể cùng được gọi trong một use case, nhưng **không cùng một lý do thay đổi**.

### 3.1. Năm ticket, một class

| Ticket giả định | Thay đổi cần làm | Vì sao class phải sửa? |
| --- | --- | --- |
| TAX-12 | Cập nhật cách tính thuế cho một quốc gia | Logic thuế nằm trong service |
| BRAND-08 | Thay logo, thứ tự dòng và tiêu đề PDF | Cấu trúc hóa đơn nằm trong service |
| DATA-21 | Đổi persistence schema | Service phụ thuộc trực tiếp cách lưu |
| MSG-14 | Chuyển email provider | Service phụ thuộc trực tiếp API gửi mail |
| ORDER-31 | Cho phép hoàn tất đơn từ trạng thái mới | Workflow vòng đời đơn nằm trong service |

Đây là bằng chứng rõ hơn một nhận xét như “service hơi to”. Các ticket có owner và acceptance criteria khác nhau, nhưng đều chạm một class.

### 3.2. Sơ đồ các trục thay đổi

~~~mermaid
flowchart TD
    S["OrderLifecycleServiceBefore"]
    T["Luật thuế"]
    W["Workflow vòng đời đơn"]
    P["Mẫu PDF / thương hiệu"]
    D["Database / persistence"]
    N["Email provider / nội dung"]
    T --> S
    W --> S
    P --> S
    D --> S
    N --> S
    S --> R["Nhiều nhóm thay đổi<br/>cùng một module"]
~~~

Mục tiêu refactoring là để thay đổi ở một trục **ít làm ảnh hưởng những trục không liên quan hơn**.

## 4. Phân biệt Divergent Change với các smell gần nhau

Hai smell có thể cùng xuất hiện nhưng mô tả hai hướng vấn đề khác nhau.

| Code smell | Câu hỏi trọng tâm | Hướng tác động |
| --- | --- | --- |
| **Divergent Change** | Một class phải đổi vì nhiều loại lý do độc lập? | Nhiều trục thay đổi hội tụ vào một module |
| **Shotgun Surgery** | Một loại thay đổi buộc sửa nhiều class/module ở nhiều nơi? | Một trục thay đổi phân tán qua nhiều module |
| **Large Class** | Class có quá nhiều dữ liệu, hành vi hoặc trách nhiệm? | Kích thước/phạm vi class lớn |
| **Long Method** | Một method chứa nhiều bước/nhánh khó hiểu? | Độ phức tạp bên trong method |
| **Duplicate Code** | Cùng một logic/tri thức bị sao chép? | Một thay đổi có thể phải cập nhật nhiều bản |
| **Feature Envy** | Method dùng dữ liệu/hành vi của object khác nhiều hơn của chính nó? | Hành vi có thể nằm sai nơi |

### 4.1. Divergent Change và Shotgun Surgery là hai chiều khác nhau

- **Divergent Change:** luật thuế, mẫu PDF và email đều khiến OrderLifecycleService phải sửa.
- **Shotgun Surgery:** thay một quy tắc thuế buộc sửa CheckoutController, InvoiceService, OrderWorker, ReportExporter và TaxHelper.

Hai smell có thể cùng tồn tại: một class vừa gom nhiều trách nhiệm, vừa có một quy tắc bị sao chép ra nhiều class. Nhưng không nên dùng hai tên thay thế cho nhau.

### 4.2. Large Class không đồng nghĩa Divergent Change

Một class 900 dòng nhưng tất cả method cùng bảo vệ một mô hình giao dịch có thể có lý do thay đổi gắn kết; kích thước vẫn đáng xem xét nhưng không đủ chứng minh Divergent Change.

Một class 120 dòng lại có thể đổi liên tục vì ba chính sách độc lập. **Số dòng là tín hiệu hỗ trợ, không phải tiêu chí quyết định.**

### 4.3. Long Method có thể là triệu chứng cục bộ

Method complete() trong ví dụ vừa xác thực, tính thuế, ghi dữ liệu, render PDF và gửi email. Đây là dấu hiệu Long Method và nhiều trách nhiệm trong một luồng. Nhưng tách method thành calculateTax(), renderInvoice() và sendEmail() trong cùng class **chưa giải quyết** Divergent Change: mọi ticket vẫn phải sửa cùng class.

### 4.4. Duplicate Code có thể làm tăng số trục thay đổi

Nếu logic thuế được copy vào presenter, batch worker và PDF renderer, thay đổi luật thuế phải sửa nhiều nơi. Đây có thể là Shotgun Surgery và Duplicate Code. Cần đưa policy chung về nơi sở hữu quy tắc, nhưng tránh gom mọi trách nhiệm của đơn hàng vào một OrderManager.

## 5. Xác định “lý do thay đổi” bằng ngữ cảnh

Một class có nhiều dependency chưa chắc có nhiều lý do thay đổi. Điều quan trọng là **dependency phục vụ trách nhiệm nào**.

Hãy phân tích từng ticket:

| Thuộc tính | Câu hỏi |
| --- | --- |
| Actor/owner | Ai yêu cầu thay đổi? Nhóm thuế, sản phẩm, vận hành hay hạ tầng? |
| Acceptance criteria | Điều kiện nào phải đúng sau thay đổi? |
| Dữ liệu | Thay đổi dữ liệu domain, schema hay cách trình bày? |
| Hành vi | Thay đổi policy, workflow hay adapter? |
| Side effect | Có ghi DB, gọi provider, phát event hay gửi thông báo? |
| Version | Có ảnh hưởng dữ liệu lịch sử/API/event đã phát hành? |
| Test | Nhóm test nào cần đổi? Nhóm nào đáng lẽ không đổi? |
| Consumer | Những caller nào thực sự cần biết chi tiết mới? |

### 5.1. Ví dụ phân loại ticket

- TAX-12: thay **quy tắc tính thuế**. Owner là nhóm chính sách thuế; cần test ma trận quốc gia, mức thuế và làm tròn.
- BRAND-08: thay **cách trình bày hóa đơn**. Owner là sản phẩm/thiết kế; cần test nội dung, thứ tự dòng và định dạng.
- DATA-21: thay **cách lưu dữ liệu**. Owner là nền tảng; cần test repository, migration và compatibility.
- MSG-14: thay **tích hợp thông báo**. Owner là hạ tầng/communications; cần contract test provider, retry và lỗi.
- ORDER-31: thay **quy tắc chuyển trạng thái**. Owner là nghiệp vụ đơn hàng; cần test transition và quyền.

Các owner có thể nằm trong cùng đội, nhưng **lý do thay đổi vẫn khác**. Ngược lại, hai nhóm khác nhau có thể cùng sở hữu một policy nếu họ đang thay đổi cùng một trách nhiệm; không dùng sơ đồ tổ chức làm tiêu chí duy nhất.

### 5.2. Cẩn thận với thay đổi liên quan có chủ đích

Khi quy định thuế đổi, hóa đơn có thể cần hiển thị thêm một dòng thuế. Đây có thể là một yêu cầu phối hợp thực sự: policy cung cấp breakdown mới và renderer hiển thị breakdown đó. Không nhất thiết phải tách thành hai module hoàn toàn độc lập nếu **hợp đồng dữ liệu giữa chúng cần cùng thay đổi**.

Mục tiêu là cô lập thay đổi không liên quan, không làm cho mọi thay đổi phải đi qua nhiều lớp chỉ để giữ một sơ đồ đẹp.

## 6. Tách trách nhiệm theo trục thay đổi, không theo số method

Với ví dụ, có thể phân chia:

| Trục thay đổi | Thành phần có thể sở hữu | Hợp đồng chính |
| --- | --- | --- |
| Quy tắc thuế | TaxPolicy | Tax facts → tax breakdown |
| Chuyển trạng thái đơn | Order / OrderLifecyclePolicy | State + command → transition |
| Lưu trữ | OrderRepository adapter | Load/save order theo contract |
| Trình bày hóa đơn | InvoiceRenderer | Invoice view model → PDF |
| Gửi thông báo | OrderNotifier adapter | Notification command → delivery result |
| Điều phối use case | CompleteOrderUseCase | Gọi các collaborator đúng thứ tự |

Đây là một cách phân ranh khả dĩ, không phải số lớp bắt buộc. Nếu InvoiceRenderer chỉ có một hàm thuần nhỏ, có thể là function/module thay vì interface/class. Nếu một adapter chỉ có một implementation và không có ranh giới cần bảo vệ, không cần tạo abstraction chỉ để đủ bảng.

### 6.1. Cohesion quan trọng hơn “mỗi class một method”

Một TaxPolicy có thể chứa nhiều method như calculate(), breakdown() và isTaxable() nếu tất cả cùng phục vụ **một chính sách thuế**. Không cần tách mỗi method thành class.

Một OrderLifecyclePolicy có thể xử lý các transition confirm(), complete() và cancel() nếu chúng cùng bảo vệ **vòng đời đơn**. Nó không nên đồng thời biết cách tạo PDF hoặc serialize database row.

### 6.2. Một use case orchestration có thể có nhiều collaborator

CompleteOrderUseCase có thể gọi policy, repository, renderer và notifier. Đó là một workflow có trách nhiệm điều phối. Nó sẽ trở thành Divergent Change nếu mỗi thay đổi chi tiết thuế, PDF, database và email buộc nó phải biết cách triển khai từng thứ, thay vì chỉ phối hợp qua contract ổn định.

## 7. Refactoring từng bước: đưa policy thuế ra khỏi service

Đầu tiên, xác định dữ liệu tối thiểu cho quyết định thuế:

~~~typescript
type TaxFacts = Readonly<{
  countryCode: string;
  taxableAmountVnd: number;
}>;

type TaxBreakdown = Readonly<{
  countryCode: string;
  rateBasisPoints: number;
  taxVnd: number;
}>;

interface TaxPolicy {
  calculate(facts: TaxFacts): TaxBreakdown;
}
~~~

Ví dụ dùng basis points để biểu diễn 10% là 1000 basis points. Contract thực tế phải định nghĩa rõ làm tròn, thuế suất hiệu lực theo ngày, loại hàng hóa, miễn/giảm và jurisdiction. Không được dùng một ví dụ đơn giản để kết luận luật thuế thật chỉ phụ thuộc quốc gia.

~~~typescript
class SimpleTaxPolicy implements TaxPolicy {
  calculate(facts: TaxFacts): TaxBreakdown {
    if (
      !Number.isSafeInteger(facts.taxableAmountVnd) ||
      facts.taxableAmountVnd < 0
    ) {
      throw new Error("Invalid taxable amount");
    }

    const rateBasisPointsByCountry: Record<string, number> = {
      VN: 1_000,
      SG: 900
    };

    const rateBasisPoints =
      rateBasisPointsByCountry[facts.countryCode];

    if (rateBasisPoints === undefined) {
      throw new Error("Unsupported tax country");
    }

    const taxVnd = Math.round(
      facts.taxableAmountVnd * rateBasisPoints / 10_000
    );

    return {
      countryCode: facts.countryCode,
      rateBasisPoints,
      taxVnd
    };
  }
}
~~~

Policy chỉ biết facts và quy tắc. Nó không cần database, PDF library hoặc email client.

### 7.1. Vì sao đây là Extract Class có căn cứ?

- Có một **trục thay đổi riêng**: luật thuế.
- Có input/output mang ý nghĩa nghiệp vụ.
- Có thể test độc lập.
- Những consumer khác cần tính thuế có thể dùng cùng policy nếu semantics/version thực sự giống.
- Thay đổi thuế không cần sửa renderer hoặc notifier.

Nếu luật thuế thực tế cần gọi service ngoài để lấy rate theo thời gian, có thể inject một TaxRateProvider port. Đừng giấu I/O trong hàm có vẻ thuần mà không mô tả lỗi và thời điểm dữ liệu.

## 8. Tách vòng đời đơn khỏi persistence và tích hợp

Một mô hình domain có thể bảo vệ transition:

~~~typescript
type OrderStatus =
  | "DRAFT"
  | "CONFIRMED"
  | "COMPLETED";

class Order {
  constructor(
    public readonly id: string,
    public readonly countryCode: string,
    public readonly subtotalVnd: number,
    public readonly customerEmail: string,
    private currentStatus: OrderStatus,
    private currentTaxVnd: number
  ) {}

  get status(): OrderStatus {
    return this.currentStatus;
  }

  get taxVnd(): number {
    return this.currentTaxVnd;
  }

  complete(tax: TaxBreakdown): void {
    if (this.currentStatus !== "CONFIRMED") {
      throw new Error("Order is not confirmed");
    }

    if (tax.countryCode !== this.countryCode) {
      throw new Error("Tax jurisdiction mismatch");
    }

    this.currentTaxVnd = tax.taxVnd;
    this.currentStatus = "COMPLETED";
  }
}
~~~

Ví dụ này giả định thuế đã được tính và xác minh cho order. Một hệ thống thực tế có thể cần kiểm tra tổng taxable amount, tax policy version và snapshot dữ liệu; phần đó phải được đưa vào contract trước khi sử dụng.

Order bảo vệ transition của chính nó. Nó không tự gọi PDF, database hoặc email. Việc tách này giảm nguy cơ một thay đổi presentation làm thay đổi domain state.

### 8.1. Đừng đưa mọi logic vào entity

Nếu Order.complete() bắt đầu truy cập TaxProvider, PdfLibrary, EmailClient và OrderDatabase, entity lại trở thành điểm hội tụ nhiều lý do thay đổi. Entity nên bảo vệ bất biến domain; application use case điều phối các boundary.

## 9. Tách rendering hóa đơn

Một renderer nhận view model đã chuẩn hóa:

~~~typescript
type InvoiceView = Readonly<{
  invoiceNumber: string;
  customerEmail: string;
  rows: ReadonlyArray<{
    label: string;
    amountVnd: number;
  }>;
  totalVnd: number;
}>;

interface InvoiceRenderer {
  render(invoice: InvoiceView): Promise<Uint8Array>;
}
~~~

Renderer chịu trách nhiệm **cách trình bày hóa đơn**. Một implementation có thể dùng PDF library; implementation khác tạo HTML hoặc file lưu trữ. Nếu format là trách nhiệm riêng, thay logo, font hoặc bố cục không nên buộc sửa TaxPolicy.

~~~typescript
class PdfInvoiceRenderer implements InvoiceRenderer {
  constructor(private readonly pdf: PdfLibrary) {}

  render(invoice: InvoiceView): Promise<Uint8Array> {
    return this.pdf.render({
      title: invoice.invoiceNumber,
      rows: invoice.rows
    });
  }
}
~~~

Đoạn adapter rút gọn để minh họa mapping. Production cần đảm bảo renderer thể hiện đầy đủ dữ liệu được yêu cầu, xử lý encoding, locale, tiền tệ, version mẫu và lỗi thư viện.

### 9.1. Không để renderer tự tính thuế

Nếu PDF renderer nhận toàn bộ Order và tự áp thuế suất, nó vừa trình bày vừa quyết định chính sách. Khi luật thuế đổi, code rendering cũng đổi; khi mẫu PDF đổi, logic thuế có nguy cơ bị ảnh hưởng. Hãy truyền **tax breakdown đã tính** theo contract.

### 9.2. Không tạo abstraction không cần thiết

Nếu ứng dụng chỉ tạo một chuỗi HTML cho một màn hình nội bộ, một function renderInvoiceHtml() có thể đủ. Interface hữu ích khi cần tách thư viện, format, version hoặc test boundary. Không cần interface cho mọi function.

## 10. Tách persistence và notification

Persistence port:

~~~typescript
interface OrderRepository {
  save(order: Order): Promise<void>;
  findById(orderId: string): Promise<Order | null>;
}
~~~

Notification port:

~~~typescript
type OrderCompletedNotice = Readonly<{
  orderId: string;
  recipient: string;
}>;

interface OrderNotifier {
  orderCompleted(
    notice: OrderCompletedNotice
  ): Promise<void>;
}
~~~

Các interface này mô tả năng lực mà use case cần. Adapter persistence chịu schema/ORM/migration; notifier chịu provider/email template/delivery status. Use case không nên đọc raw SQL row hoặc ghép JSON riêng của nhà cung cấp email.

### 10.1. Email template có thể là một trục thay đổi riêng

Nếu nội dung email, locale và branding đổi thường xuyên, tách OrderCompletedTemplate hoặc template renderer có thể hợp lý. Nhưng nếu notifier chỉ gửi một notification event đến hệ thống chuyên trách, thêm nhiều lớp template có thể là quá mức. Hãy dựa vào owner và tần suất thay đổi thật.

### 10.2. Persistence mapper vẫn có thể giữ vai trò

Divergent Change không có nghĩa “mapper phải bị xóa”. Mapper có thể là nơi duy nhất biết schema database. Mục tiêu là để schema đổi chỉ ảnh hưởng adapter/mapping, không làm TaxPolicy hoặc InvoiceRenderer phải thay.

## 11. Use case sau refactoring: điều phối, không sở hữu mọi chính sách

~~~typescript
type CompleteOrderCommand = Readonly<{
  orderId: string;
}>;

type CompletionResult = Readonly<{
  orderId: string;
  invoicePdf: Uint8Array;
}>;

interface InvoiceViewFactory {
  fromOrder(order: Order): InvoiceView;
}

class CompleteOrderUseCase {
  constructor(
    private readonly orders: OrderRepository,
    private readonly taxPolicy: TaxPolicy,
    private readonly invoiceViews: InvoiceViewFactory,
    private readonly renderer: InvoiceRenderer,
    private readonly notifier: OrderNotifier
  ) {}

  async execute(
    command: CompleteOrderCommand
  ): Promise<CompletionResult> {
    const order = await this.orders.findById(command.orderId);
    if (!order) {
      throw new Error("Order not found");
    }

    const tax = this.taxPolicy.calculate({
      countryCode: order.countryCode,
      taxableAmountVnd: order.subtotalVnd
    });

    order.complete(tax);
    await this.orders.save(order);

    const invoice = this.invoiceViews.fromOrder(order);
    const invoicePdf = await this.renderer.render(invoice);

    await this.notifier.orderCompleted({
      orderId: order.id,
      recipient: order.customerEmail
    });

    return {
      orderId: order.id,
      invoicePdf
    };
  }
}
~~~

Use case còn nhiều dependency, nhưng trách nhiệm chính của nó là **điều phối việc hoàn tất đơn**. Nó không biết cách tính thuế, vẽ PDF, lưu row hoặc gửi HTTP email. Những contract có thể thay đổi độc lập đã được đặt ở boundary tương ứng.

**Lưu ý:** ví dụ trên chưa phải workflow production hoàn chỉnh. Nếu lưu đơn thành công nhưng render PDF hoặc gửi email lỗi, đơn vẫn có thể ở COMPLETED. Hệ thống thật cần xác định rõ completion có phụ thuộc vào PDF/email hay không, dùng transaction/outbox/job/retry phù hợp và không khẳng định notification đã gửi chỉ vì command thành công.

### 11.1. Use case có thể thay đổi vì workflow

Nếu yêu cầu thay thứ tự “ghi đơn trước hay phát event sau”, CompleteOrderUseCase có thể phải đổi. Đây vẫn có thể là **một lý do thay đổi gắn kết**: quy trình hoàn tất đơn. Đừng tiếp tục tách orchestration thành hàng chục class chỉ để use case không bao giờ thay.

### 11.2. Ranh giới side effect cần rõ

Một lựa chọn đáng tin cậy là ghi trạng thái đơn và outbox event trong cùng transaction; worker gửi email và tạo PDF theo policy riêng. Cách đó có thể thay đổi behavior/latency so với ví dụ. Chỉ áp dụng khi yêu cầu reliability phù hợp, và phải test duplicate delivery, retry và idempotency.

## 12. Sơ đồ sau refactoring

~~~mermaid
flowchart TD
    C["CompleteOrderCommand"] --> U["CompleteOrderUseCase"]
    U --> T["TaxPolicy"]
    U --> O["Order domain transition"]
    U --> R["OrderRepository port"]
    U --> V["InvoiceViewFactory"]
    V --> I["InvoiceRenderer port"]
    U --> N["OrderNotifier port"]
    R --> DB["Persistence adapter"]
    I --> PDF["PDF adapter"]
    N --> EMAIL["Email adapter"]
~~~

Sơ đồ tách **chính sách domain**, **điều phối use case** và **chi tiết tích hợp**. Một ticket thuế có thể tập trung vào TaxPolicy; một ticket PDF tập trung vào renderer; một ticket database tập trung adapter.

## 13. Đừng tách class chỉ vì thấy nhiều loại method

Một class có thể có nhiều method nhưng vẫn cohesive:

~~~typescript
class Money {
  constructor(
    public readonly amountMinor: bigint,
    public readonly currency: string
  ) {}

  add(other: Money): Money {
    if (this.currency !== other.currency) {
      throw new Error("Currency mismatch");
    }
    return new Money(
      this.amountMinor + other.amountMinor,
      this.currency
    );
  }

  isZero(): boolean {
    return this.amountMinor === 0n;
  }

  negate(): Money {
    return new Money(-this.amountMinor, this.currency);
  }
}
~~~

Money có nhiều phép toán nhưng chúng cùng phục vụ **một khái niệm giá trị tiền**. Nếu tách MoneyAdder, MoneyZeroChecker, MoneyNegator chỉ để mỗi class có một method, thiết kế sẽ phân mảnh.

### 13.1. Một class orchestration nhiều dependency vẫn có thể cohesive

Một use case cần repository, policy, event publisher và clock có thể có một lý do thay đổi: **quy trình của use case đó**. Nhưng nếu nó còn chứa công thức thuế, HTML template, SQL và provider SDK, cần điều tra thêm.

### 13.2. Đừng nhầm nhiều nhánh nghiệp vụ với nhiều lý do thay đổi

Một OrderLifecyclePolicy có thể có các nhánh confirm, complete, cancel. Nếu tất cả đều thuộc **vòng đời đơn** và cùng bảo vệ invariants, chúng có thể ở chung. Số nhánh nhiều chỉ là tín hiệu cần kiểm tra độ phức tạp.

## 14. Phân biệt trách nhiệm với tổ chức nhóm

“Luật thuế do team A, PDF do team B” là bằng chứng hữu ích nhưng không đủ. Một team có thể sở hữu nhiều policy độc lập; nhiều team có thể cùng thay đổi một hợp đồng domain.

Hãy dùng **lý do nghiệp vụ và volatility**:

- Chính sách nào có thay đổi độc lập theo thời gian?
- Những thay đổi nào cần chuyên môn và test khác nhau?
- Thành phần nào là nguồn có thẩm quyền của quy tắc?
- Ai chịu trách nhiệm khi contract bị vi phạm?
- Có cần version hóa khác nhau không?
- Một thay đổi có nên được release độc lập không?

Đừng tách class chỉ để phản chiếu sơ đồ tổ chức hiện tại. Cơ cấu nhóm thay đổi; boundary code nên phản ánh **cohesion và hướng thay đổi ổn định**.

## 15. Dùng lịch sử commit và ticket làm bằng chứng

Có thể lấy một khoảng thời gian phù hợp, chẳng hạn vài tháng hoặc một chu kỳ release, rồi phân loại các commit sửa class đang nghi vấn.

Ví dụ dữ liệu minh họa:

| Commit/ticket | Nội dung | Trục thay đổi |
| --- | --- | --- |
| TAX-12 | Thay rate và cách làm tròn | Tax policy |
| BRAND-08 | Đổi header và font PDF | Invoice presentation |
| DATA-21 | Đổi cột và migration | Persistence |
| MSG-14 | Thay endpoint email | Notification integration |
| ORDER-31 | Cho phép transition mới | Order lifecycle |
| TAX-19 | Thêm miễn thuế theo loại hàng | Tax policy |
| BRAND-11 | Bổ sung ngôn ngữ hóa đơn | Invoice presentation |
| DATA-25 | Tối ưu truy vấn lịch sử | Persistence |

Nếu tất cả commit đều sửa OrderLifecycleService, đó là bằng chứng change coupling. Nhưng cần đọc diff để xem có thực sự thay đổi nhiều trách nhiệm trong cùng file hay class chỉ là điểm wiring cần sửa.

### 15.1. Thống kê lý do, không chỉ đếm số commit

Một bảng pivot theo **class × change reason** có thể cho thấy:

| Class | Tax | Workflow | PDF | Persistence | Notification |
| --- | ---: | ---: | ---: | ---: | ---: |
| OrderLifecycleService | 2 | 1 | 2 | 2 | 1 |
| TaxPolicy | 2 | 0 | 0 | 0 | 0 |
| InvoiceRenderer | 0 | 0 | 2 | 0 | 0 |
| OrderRepositoryAdapter | 0 | 0 | 0 | 2 | 0 |
| EmailNotifierAdapter | 0 | 0 | 0 | 0 | 1 |

Bảng là ví dụ về cách tổ chức bằng chứng, không phải metric chuẩn hóa. OrderLifecycleService có thay đổi ở nhiều cột; các module sau refactoring tập trung theo trục.

### 15.2. Đọc diff và reviewer context

Một commit có thể sửa nhiều file vì format hoặc rename; một file có thể thay đổi vì nhiều lý do trong cùng PR. Hãy đọc ticket, review discussion, test và code diff để phân loại chính xác, không chỉ dùng git log --stat.

## 16. Chỉ số hỗ trợ chẩn đoán

| Chỉ số/tín hiệu | Cách dùng | Giới hạn |
| --- | --- | --- |
| **Change coupling** | Những class nào thường cùng đổi theo một ticket? | Cùng đổi vì contract chung chưa chắc xấu |
| **Reasons per class** | Phân loại nguyên nhân thay đổi trong lịch sử | Phân loại phụ thuộc chất lượng ticket |
| **Churn** | File nào có tần suất thay đổi cao? | File trung tâm có thể hợp lý khi orchestration |
| **Fan-in/fan-out** | Bao nhiêu caller và dependency ảnh hưởng class? | Nhiều caller không tự chứng minh nhiều trách nhiệm |
| **Test change coupling** | Test của trách nhiệm khác có phải sửa cùng nhau? | Test snapshot/implementation detail có thể quá mong manh |
| **Cyclomatic complexity** | Nhánh điều kiện trong method/class | Không đo trực tiếp số lý do thay đổi |
| **Số dependency** | Class phải biết bao nhiêu port/library? | Use case orchestration có thể cần nhiều port |
| **Duplicate policy** | Cùng một quy tắc xuất hiện ở nhiều nơi? | Hai policy khác version có thể trông giống |
| **Review ownership** | Nhiều nhóm review cùng class vì các lĩnh vực khác nhau? | Cơ cấu nhóm không phải tiêu chí kiến trúc duy nhất |
| **Regression history** | Thay đổi một trục có làm lỗi trục khác? | Cần tìm nguyên nhân, không quy mọi bug cho smell |

Không có ngưỡng phổ quát như “trên 5 dependency là Divergent Change”. Metrics giúp **chọn class để đọc sâu** và đánh giá sau refactor; kết luận cần dựa vào requirement và hành vi.

## 17. Kiểm thử trước khi refactor: characterization tests

Trước khi chia class, hãy ghi lại hành vi hiện có ở các boundary. Ví dụ một test đơn giản cho service cũ:

~~~typescript
describe("OrderLifecycleServiceBefore", () => {
  it("calculates tax for a supported country", () => {
    const service = new OrderLifecycleServiceBefore(
      { save: async () => undefined },
      { send: async () => undefined },
      { render: async () => new Uint8Array() }
    );

    const order: Order = {
      id: "order-1",
      countryCode: "VN",
      subtotalVnd: 100_000,
      taxVnd: 0,
      status: "CONFIRMED",
      customerEmail: "customer@example.test"
    };

    expect(service.calculateTax(order)).toBe(10_000);
  });
});
~~~

Test này ghi nhận behavior ví dụ cho VN, nhưng chưa bao phủ mọi luật thuế. Trước khi chuyển policy, nên ghi thêm case country không hỗ trợ, amount 0, amount không nguyên, làm tròn và dữ liệu boundary theo yêu cầu thật.

### 17.1. Test side effect và thứ tự

~~~typescript
it("persists before rendering and notifying in the legacy flow", async () => {
  const events: string[] = [];

  const service = new OrderLifecycleServiceBefore(
    {
      save: async () => {
        events.push("save");
      }
    },
    {
      send: async () => {
        events.push("email");
      }
    },
    {
      render: async () => {
        events.push("render");
        return new Uint8Array([1]);
      }
    }
  );

  const order: Order = {
    id: "order-2",
    countryCode: "VN",
    subtotalVnd: 100_000,
    taxVnd: 0,
    status: "CONFIRMED",
    customerEmail: "customer@example.test"
  };

  await service.complete(order);

  expect(events).toEqual(["save", "render", "email"]);
});
~~~

Test này bảo vệ thứ tự **của ví dụ cũ**. Nếu workflow mới dùng outbox hoặc async worker, thứ tự quan sát có thể thay đổi; đó là quyết định kiến trúc cần acceptance criteria và tests riêng, không nên vô tình đổi trong một refactor thuần.

### 17.2. Test lỗi giữa các bước

Cần xác định điều gì xảy ra nếu:

- Save thất bại.
- Render PDF thất bại sau khi save thành công.
- Email provider timeout sau khi gửi thành công.
- Worker retry sau khi process crash.
- Hai request cùng hoàn tất một order.

Đặc biệt, timeout email không chứng minh email chưa được gửi. Nếu cần exactly-once effect, phải thiết kế idempotency/deduplication và reconciliation phù hợp; một unit test mock không thể chứng minh điều đó.

## 18. Test theo từng trách nhiệm sau refactoring

### 18.1. Tax policy test

~~~typescript
describe("SimpleTaxPolicy", () => {
  const policy = new SimpleTaxPolicy();

  it.each([
    ["VN", 100_000, 10_000],
    ["SG", 100_000, 9_000],
    ["VN", 0, 0]
  ] as const)(
    "calculates tax for %s",
    (countryCode, taxableAmountVnd, expected) => {
      expect(policy.calculate({
        countryCode,
        taxableAmountVnd
      }).taxVnd).toBe(expected);
    }
  );

  it("rejects an unsupported jurisdiction", () => {
    expect(() => policy.calculate({
      countryCode: "XX",
      taxableAmountVnd: 100_000
    })).toThrow("Unsupported tax country");
  });
});
~~~

Các tỷ lệ chỉ là ví dụ học thuật. Test production phải lấy policy version và fixtures đã được nghiệp vụ/pháp lý xác nhận; không hardcode những số này vào hệ thống thật chỉ dựa trên bài học.

### 18.2. Domain transition test

~~~typescript
describe("Order.complete", () => {
  it("moves a confirmed order to completed", () => {
    const order = new Order(
      "order-3",
      "VN",
      100_000,
      "customer@example.test",
      "CONFIRMED",
      0
    );

    order.complete({
      countryCode: "VN",
      rateBasisPoints: 1_000,
      taxVnd: 10_000
    });

    expect(order.status).toBe("COMPLETED");
    expect(order.taxVnd).toBe(10_000);
  });

  it("rejects completion from draft", () => {
    const order = new Order(
      "order-4",
      "VN",
      100_000,
      "customer@example.test",
      "DRAFT",
      0
    );

    expect(() => order.complete({
      countryCode: "VN",
      rateBasisPoints: 1_000,
      taxVnd: 10_000
    })).toThrow("Order is not confirmed");

    expect(order.status).toBe("DRAFT");
  });
});
~~~

Test kiểm tra invariant trong một instance. Nó không thay thế transaction/optimistic locking khi nhiều process cùng đọc và ghi order.

### 18.3. Renderer contract test

Renderer cần được kiểm tra với InvoiceView đã chuẩn hóa: invoice number, các dòng tiền, currency/locale, encoding và lỗi render. Không nên kiểm tra renderer bằng cách dựng database row hoặc gọi tax policy trực tiếp, vì đó là trách nhiệm khác.

### 18.4. Repository adapter test

Repository cần test mapping domain ↔ persistence, missing row, schema version, transaction và optimistic concurrency khi contract yêu cầu. Test tax không nên bị buộc sửa chỉ vì tên cột database đổi.

### 18.5. Notifier adapter test

Notifier cần test payload, recipient, template version, provider error, timeout, retry và idempotency/deduplication nếu có. Test renderer không cần biết endpoint email.

## 19. Kiểm thử use case sau khi tách

Một test orchestration có thể dùng fake ports để kiểm tra luồng:

~~~typescript
describe("CompleteOrderUseCase", () => {
  it("coordinates tax, persistence, rendering and notification", async () => {
    const order = new Order(
      "order-5",
      "VN",
      100_000,
      "customer@example.test",
      "CONFIRMED",
      0
    );

    const events: string[] = [];

    const useCase = new CompleteOrderUseCase(
      {
        findById: async () => order,
        save: async () => {
          events.push("save");
        }
      },
      new SimpleTaxPolicy(),
      {
        fromOrder: current => {
          events.push("invoice-view");
          return {
            invoiceNumber: current.id,
            customerEmail: current.customerEmail,
            rows: [
              { label: "Subtotal", amountVnd: current.subtotalVnd },
              { label: "Tax", amountVnd: current.taxVnd }
            ],
            totalVnd: current.subtotalVnd + current.taxVnd
          };
        }
      },
      {
        render: async () => {
          events.push("render");
          return new Uint8Array([1, 2, 3]);
        }
      },
      {
        orderCompleted: async () => {
          events.push("notify");
        }
      }
    );

    const result = await useCase.execute({
      orderId: "order-5"
    });

    expect(result.orderId).toBe("order-5");
    expect(events).toEqual([
      "save",
      "invoice-view",
      "render",
      "notify"
    ]);
  });
});
~~~

Test minh họa thứ tự của implementation này. Khi dùng transaction/outbox thật, nên test qua port và integration để bảo vệ guarantee thực tế, không khóa use case vào một thứ tự giả định nếu contract cho phép xử lý bất đồng bộ.

### 19.1. Đừng tạo một test khổng lồ thay thế các test trách nhiệm

Một test end-to-end có thể xác minh quy trình tổng thể, nhưng không nên là nơi duy nhất xác minh công thức thuế, mapping schema, format PDF và email. Mỗi boundary cần test phù hợp; end-to-end kiểm tra tích hợp các boundary.

## 20. Tách class có thể làm lộ Duplicate Code — xử lý có chọn lọc

Khi tách TaxPolicy, có thể phát hiện CheckoutTaxCalculator và InvoiceTaxCalculator đang copy cùng một công thức. Nếu hai nơi cùng thực hiện **một chính sách cùng version**, hãy tập trung policy.

Nhưng đừng gộp nếu một nơi dùng **tax estimate** và nơi kia dùng **tax actually assessed**, hoặc áp dụng jurisdiction/version khác nhau. Cùng một công thức nhìn giống nhau không chứng minh cùng ngữ nghĩa.

### 20.1. Chia sẻ policy, không chia sẻ mọi helper

Một hàm roundCurrency() có thể được dùng bởi nhiều policy nếu contract về currency/rounding giống nhau. Một class CommonBusinessHelper chứa mọi hàm tiện ích có thể lại thành Large Class và nguồn phụ thuộc mới.

### 20.2. Tránh tạo Shotgun Surgery ngược

Nếu TaxPolicy chỉ cung cấp rateForCountry() nhưng mỗi consumer tự tính taxable base, miễn giảm và rounding khác nhau, policy vẫn phân tán. Xác định **toàn bộ trách nhiệm chính sách** cần tập trung, không chỉ một hằng số.

## 21. Tránh Feature Envy khi di chuyển hành vi

Một method trong OrderLifecycleService có thể liên tục đọc order.countryCode, order.subtotalVnd, order.status rồi quyết định trạng thái. Hãy hỏi phần nào thuộc domain order, phần nào thuộc tax policy, phần nào là orchestration.

- Chuyển transition state vào Order/OrderLifecyclePolicy khi đó là invariant của order.
- Chuyển công thức thuế vào TaxPolicy vì đó là trách nhiệm thuế.
- Giữ trình tự gọi collaborator trong CompleteOrderUseCase.
- Không chuyển tất cả method vào Order chỉ vì method đọc dữ liệu order.

**Move Method** đúng chỗ giảm Feature Envy; chuyển sai chỗ có thể tạo Large Class mới.

## 22. Tránh over-splitting: khi nào không cần Extract Class?

Một số trường hợp giữ nguyên có thể đúng:

1. Hai method chỉ khác nhau ở cách format nội bộ nhưng cùng một chính sách và cùng owner.
2. Một class nhỏ có cohesion cao, chưa có bằng chứng thay đổi độc lập.
3. Một factory chỉ có vài dòng khởi tạo và không che giấu dependency/lifecycle.
4. Một use case có nhiều collaborator nhưng chỉ có một trách nhiệm điều phối.
5. Một class domain có nhiều operation nhưng cùng bảo vệ một aggregate invariant.
6. Một adapter đơn giản chỉ dùng ở một nơi và chưa có lý do thay thế.

Không cần tạo interface, class và file mới cho mỗi method. **Chi phí gián tiếp** gồm navigation, wiring, test fixture, dependency graph và onboarding. Chỉ tách khi lợi ích cô lập lý do thay đổi lớn hơn chi phí.

## 23. Ranh giới giữa domain, application và infrastructure

| Lớp kiến trúc | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Domain** | Quy tắc và bất biến nghiệp vụ là gì? | TaxPolicy, Order.complete() |
| **Application** | Use case phối hợp những bước nào? | CompleteOrderUseCase |
| **Infrastructure** | Gọi database/provider hoặc tạo file ra sao? | OrderRepositoryAdapter, PdfAdapter, EmailAdapter |
| **Presentation** | Dữ liệu được hiển thị thế nào? | Invoice response/formatter |

Các lớp có thể nằm trong cùng module/package tùy kiến trúc. Không cần tạo nhiều deployment unit hoặc microservice để có boundary.

### 23.1. Dependency direction

Application/domain nên phụ thuộc vào contract cần dùng; infrastructure triển khai contract đó. Nếu TaxPolicy import ORM entity hoặc InvoiceRenderer gọi trực tiếp OrderDatabase, ranh giới có thể bị đảo.

### 23.2. Đừng đặt mọi interface ở một thư mục “interfaces” rồi quên owner

Interface nên gần với consumer/contract có ý nghĩa. Một interface do domain sở hữu có thể khác interface do adapter sở hữu. Vị trí file không quyết định dependency direction; **import graph và ownership mới quan trọng**.

## 24. Versioning và dữ liệu lịch sử

Khi tách trách nhiệm, hãy kiểm tra:

- Tax rate được áp dụng theo ngày nào?
- Đơn cũ có lưu tax breakdown và policy version không?
- PDF đã phát hành có phải tái tạo y hệt không?
- Email template cũ có cần replay hoặc audit không?
- Persistence row version cũ còn được đọc không?
- Public API/event có field mới hoặc đổi tên không?
- Worker retry có thể thực hiện notification hai lần không?

Ví dụ, một đơn hoàn tất năm trước không nên tự động được render lại với logo, thuế suất hoặc định dạng mới nếu nghiệp vụ yêu cầu **bản hóa đơn lịch sử**. Có thể cần snapshot artifact, template version hoặc tax policy version.

### 24.1. Không dùng policy hiện tại cho mọi bản ghi lịch sử

Tách TaxPolicy không đồng nghĩa mọi record đều gọi cùng implementation hiện tại. Có thể cần TaxPolicyVersionResolver hoặc snapshot kết quả đã chốt. Chỉ thêm cơ chế version khi yêu cầu audit/compliance thật sự cần; không tạo registry version phức tạp theo suy đoán.

### 24.2. API compatibility

Nếu OrderLifecycleService là public SDK được consumer ngoài repo gọi, việc chia class không có nghĩa xóa method cũ ngay. Có thể giữ facade tương thích, chuyển tiếp sang use case mới, đánh dấu deprecated và lên kế hoạch loại bỏ theo version.

## 25. Quy trình refactoring theo bằng chứng

### Bước 1 — Chọn class và khoảng thời gian quan sát

Chọn một class có dấu hiệu thay đổi thường xuyên. Đọc các ticket/PR/commit gần đây trong một chu kỳ đủ đại diện. Không suy từ một lần sửa lớn.

### Bước 2 — Phân loại lý do thay đổi

Tạo bảng class × reason: policy, workflow, persistence, integration, presentation, security, performance. Ghi ví dụ diff và owner. Nếu nhiều lý do chỉ là các bước của cùng một policy, không tách vội.

### Bước 3 — Xác định contract và caller

Đọc public method, caller, serialization, DI, job, plugin và test. Xác định side effect, transaction và dữ liệu lịch sử. Không chỉ tìm text trong một file rồi kết luận đã biết toàn bộ consumer.

### Bước 4 — Viết characterization tests

Bảo vệ output, exception, thứ tự side effect và state transition hiện tại. Test cả success, invalid input, no data, dependency unavailable và retry khi có liên quan.

### Bước 5 — Chọn một trục thay đổi rõ nhất

Ví dụ bắt đầu với tax policy vì có công thức độc lập và test riêng. Extract class/policy với input/output có nghĩa. Không tách tất cả trách nhiệm cùng lúc.

### Bước 6 — Chuyển caller từng bước

Thay code cũ dùng calculateTax() bằng TaxPolicy; giữ compatibility wrapper nếu có caller bên ngoài. Kiểm tra các consumer khác và tránh tạo bản sao policy mới.

### Bước 7 — Tách adapter và presentation khi có bằng chứng

Chỉ tách PDF/email/persistence nếu chúng có contract và lý do thay đổi riêng. Dùng port/adapter để cô lập SDK/ORM, không để domain biết chi tiết bên ngoài.

### Bước 8 — Giữ orchestration nhất quán

Xác định thứ tự save/render/notify, transaction/outbox, lỗi giữa chừng, retry và idempotency. Nếu thay workflow, ghi thành thay đổi riêng với test tương ứng.

### Bước 9 — Đánh giá lại change coupling

Sau refactor, thử suy nghĩ về một ticket đổi thuế, một ticket đổi PDF, một ticket đổi database. Những thành phần không thuộc trục đó có còn phải sửa không? Nếu vẫn phải, xem contract nào đang rò.

### Bước 10 — Dừng khi cohesion đã đủ

Không tiếp tục tách chỉ vì class mới có hơn một method. Dừng khi mỗi module có một nhóm trách nhiệm gắn kết và caller phụ thuộc vào contract ổn định.

## 26. Những sai lầm thường gặp

### Sai lầm 1 — Dùng số dòng làm định nghĩa Divergent Change

Class ngắn vẫn có thể đổi vì nhiều lý do. Class dài có thể cohesive. Dùng lịch sử và requirements.

### Sai lầm 2 — Tách mỗi method thành một class

Làm tăng navigation và wiring, nhưng không chắc giảm lý do thay đổi. Nhóm các method theo policy/owner.

### Sai lầm 3 — Chỉ Extract Function trong cùng class

Tăng readability của method nhưng class vẫn phải đổi vì thuế, PDF, DB và email. Cần tách trách nhiệm qua boundary khi có bằng chứng.

### Sai lầm 4 — Tách use case orchestration thành quá nhiều lớp

Một workflow có thể cần nhiều collaborator. Không phải dependency count cao là nhiều lý do thay đổi.

### Sai lầm 5 — Dồn mọi method vào domain entity

Entity có thể thành God Object, phụ thuộc I/O và vi phạm ranh giới. Giữ domain policy, application và adapter đúng vai trò.

### Sai lầm 6 — Gộp mọi policy vào CommonService

Một service tiện ích toàn cục có thể trở thành điểm hội tụ mới. Chỉ chia sẻ quy tắc có cùng semantics và version.

### Sai lầm 7 — Chia class theo sơ đồ tổ chức

Team ownership thay đổi; code boundary cần dựa trên trách nhiệm và hướng thay đổi ổn định, không chỉ tên nhóm.

### Sai lầm 8 — Bỏ qua thứ tự side effect

Refactor có thể đổi từ save → render → notify thành notify → save. Hậu quả khác dù output cuối giống. Test thứ tự khi nó là contract.

### Sai lầm 9 — Giả định gửi email lỗi nghĩa là chưa gửi

Timeout có thể xảy ra sau khi provider đã nhận. Cần idempotency/deduplication và reconciliation, không retry mù.

### Sai lầm 10 — Xóa mapper vì nó “chỉ chuyển đổi”

Mapper có thể bảo vệ schema version, dữ liệu lịch sử, đơn vị, null semantics và validation. Giữ boundary, đơn giản hóa phần chuyển tiếp thực sự.

### Sai lầm 11 — Không tách lỗi sửa bug khỏi refactoring

Nếu code cũ tính thuế sai, sửa kết quả là thay đổi behavior. Ghi acceptance criteria riêng và test; không tuyên bố refactor thuần bảo toàn hành vi.

### Sai lầm 12 — Chỉ nhìn commit count

Một class có nhiều commit vì nhiều feature nhưng vẫn có thể là orchestration cohesive. Đọc nội dung thay đổi, ticket và test.

### Sai lầm 13 — Tạo interface cho mọi collaborator

Abstraction chỉ hữu ích khi bảo vệ contract, dependency hoặc khả năng thay thế. Một function thuần có thể đủ.

### Sai lầm 14 — Để adapter biết nghiệp vụ quá nhiều

Adapter có thể parse schema provider nhưng không nên tự quyết định chính sách domain không thuộc nó. Map dữ liệu và trả lỗi chuẩn hóa.

### Sai lầm 15 — Không xét policy version

Đơn lịch sử có thể cần tax/format version cũ. Dùng policy hiện tại cho mọi dữ liệu có thể phá audit.

### Sai lầm 16 — Xem mọi thay đổi nhiều module là Shotgun Surgery

Một thay đổi public contract hoặc workflow liên phòng ban có thể cần nhiều module. Phân biệt sửa do contract thật với sửa do coupling vô tình.

## 27. Bài tập thực hành

### Bài A — Một class, bốn ticket

CustomerService bị sửa vì đổi chính sách loyalty, đổi email template, đổi database và đổi định dạng CSV.

**Gợi ý:** Có nhiều trục thay đổi độc lập. Lập bảng lý do, xác định owner, rồi cân nhắc policy, notifier, repository và exporter riêng.

### Bài B — Class lớn nhưng cohesive

Money có 18 method cho cộng, trừ, so sánh, làm tròn và quy đổi cùng currency contract.

**Gợi ý:** Số method lớn không tự là Divergent Change. Xem các method có cùng trách nhiệm và lý do thay đổi không; currency conversion có thể cần policy/rate provider riêng nếu khác trục.

### Bài C — Một method dài

completeOrder() vừa validate, tính thuế, save, render PDF và gửi email.

**Gợi ý:** Có Long Method và dấu hiệu nhiều trách nhiệm. Extract Function có thể cải thiện đọc, nhưng muốn giảm Divergent Change cần tách policy/adapter phù hợp.

### Bài D — Một thay đổi, nhiều class

Đổi cách tính VAT phải sửa checkout, report, invoice và worker.

**Gợi ý:** Đây có thể là Shotgun Surgery và Duplicate Code. Tìm policy thuế bị sao chép, tạo nguồn có thẩm quyền theo version. Không nhầm với một class có nhiều lý do thay đổi.

### Bài E — Một use case có nhiều dependency

CompleteOrderUseCase gọi repository, TaxPolicy, renderer và notifier nhưng chỉ điều phối workflow hoàn tất.

**Gợi ý:** Nhiều dependency không tự là smell. Kiểm tra use case có tự triển khai chi tiết của chúng hay chỉ gọi contract.

### Bài F — Mapper thay đổi theo schema

OrderMapper phải sửa mỗi khi DB đổi column và event v1/v2 đổi field.

**Gợi ý:** Mapper có thể đang có một trách nhiệm chung là chuyển schema ngoài sang domain. Có thể tách versioned decoder nếu mỗi schema có semantics riêng; không đưa mapping vào domain chỉ để bỏ class.

### Bài G — Notification timeout

Email provider timeout sau khi đã nhận request; service retry và khách nhận hai email.

**Gợi ý:** Đây là reliability/idempotency problem ở integration, không chỉ Divergent Change. Tách notifier adapter, dùng deduplication key/outbox khi yêu cầu.

### Bài H — Thay logo làm tax test lỗi

Đổi PDF header khiến unit test TaxPolicy thất bại vì test dựng toàn bộ OrderLifecycleService.

**Gợi ý:** Test coupling có thể phản ánh boundary trộn. Viết tax policy test độc lập và renderer test riêng; vẫn giữ integration test cho use case.

### Bài I — Tách quá nhỏ

Một class InvoiceRenderer có render() và formatMoney(); team muốn tách MoneyFormatter riêng dù chỉ dùng một nơi.

**Gợi ý:** Kiểm tra lý do thay đổi. Nếu format tiền thuộc renderer locale và không có contract độc lập, giữ function private có thể đủ.

### Bài J — Nhiều owner nhưng một policy

Hai nhóm thuế và hóa đơn cùng thay đổi cách thể hiện tax breakdown vì yêu cầu pháp lý mới.

**Gợi ý:** Không nhất thiết tách xa. Xác định tax breakdown contract chung và version; renderer tiêu thụ contract. Nhiều nhóm tham gia không tự chứng minh hai trách nhiệm.

### Bài K — Adapter và domain lẫn nhau

TaxPolicy import ORM entity và đọc row.tax_rate_column.

**Gợi ý:** Domain phụ thuộc persistence schema. Chuyển mapping sang repository/adapter, truyền TaxFacts đã chuẩn hóa.

### Bài L — Thay đổi workflow có chủ đích

Yêu cầu mới quy định chỉ gửi email sau khi invoice được lưu bền vững. CompleteOrderUseCase phải đổi thứ tự orchestration.

**Gợi ý:** Đây có thể là thay đổi thuộc cùng trách nhiệm workflow. Viết test thứ tự, transaction/outbox và failure behavior; không cần tách use case chỉ để tránh sửa.

### Bài M — Chỉ số churn cao

Một file OrderApplicationService có churn cao nhất repository, nhưng tất cả commit đều thay đổi các bước điều phối use case.

**Gợi ý:** Churn là tín hiệu, không kết luận. Đọc ticket và xem các chi tiết policy có rò vào file không; nếu class chỉ điều phối cohesive, có thể giữ.

### Bài N — Tax policy theo thời điểm

Đơn năm trước cần tính lại theo tax rate hiệu lực lúc đó, nhưng hệ thống chỉ có policy hiện tại.

**Gợi ý:** Cần tax policy version/effective date hoặc snapshot. Tách class không tự giải quyết dữ liệu lịch sử; bổ sung contract và migration/test.

## 28. Checklist chẩn đoán Divergent Change

- [ ] Tôi nêu được **những loại yêu cầu độc lập** đã khiến class thay đổi.
- [ ] Tôi dùng ticket/commit/diff/test thực tế, không chỉ cảm giác class lớn.
- [ ] Tôi phân biệt Divergent Change với Shotgun Surgery theo hướng thay đổi.
- [ ] Tôi kiểm tra Long Method, Large Class, Duplicate Code và Feature Envy như dấu hiệu liên quan, không gắn nhãn tự động.
- [ ] Tôi biết mỗi nhóm method đang bảo vệ policy hoặc contract nào.
- [ ] Tôi phân biệt domain policy, workflow orchestration, persistence, rendering và notification.
- [ ] Tôi không tách method/class chỉ để giảm LOC hoặc số dòng.
- [ ] Tôi giữ các mapper có trách nhiệm schema/version/validation.
- [ ] Tôi không để domain phụ thuộc ORM, provider SDK hoặc PDF library.
- [ ] Tôi thiết kế input/output theo facts và result có nghĩa.
- [ ] Tôi bảo vệ public API, event, dữ liệu lịch sử và policy version.
- [ ] Tôi có characterization tests trước khi thay cấu trúc.
- [ ] Tôi test từng trách nhiệm và vẫn giữ integration test cho workflow.
- [ ] Tôi bảo vệ thứ tự side effect, transaction, retry và idempotency.
- [ ] Tôi tách bug fix/thay đổi policy khỏi refactoring bảo toàn hành vi.
- [ ] Tôi xem xét change coupling, churn và test coupling nhưng không dùng chúng làm phán quyết duy nhất.
- [ ] Tôi tránh God Object, CommonService và interface không có contract rõ.
- [ ] Tôi dừng refactoring khi các module đủ cohesive và thay đổi không liên quan đã được cô lập.

## 29. Kết luận

**Divergent Change là dấu hiệu một class đang có nhiều lý do độc lập để thay đổi.** Một service có thể bị sửa vì luật thuế, mẫu hóa đơn, database và email provider; đó là rủi ro về trách nhiệm dù class chưa quá dài. Cần đọc ticket, lịch sử thay đổi, caller và test để xác định các trục thực sự độc lập. Đừng nhầm với Shotgun Surgery, nơi một thay đổi lại buộc sửa nhiều class.

Refactoring có căn cứ thường bắt đầu bằng việc **đưa từng policy hoặc chi tiết tích hợp về boundary có owner rõ**, rồi giữ use case làm nhiệm vụ điều phối. Nhưng không cần tách mỗi method thành một class: một domain object cohesive có thể có nhiều hành vi, một use case có thể có nhiều collaborator, và một mapper có thể đáng giữ vì bảo vệ schema/version. Thành công được thể hiện khi **một thay đổi ở một trục ít làm những trách nhiệm không liên quan phải sửa hơn**, trong khi behavior, contract và độ tin cậy của workflow vẫn được bảo vệ bằng test.
