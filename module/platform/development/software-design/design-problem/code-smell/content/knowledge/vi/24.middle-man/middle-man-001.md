# Nhận diện lớp chỉ chuyển tiếp lời gọi (Middle Man)

Một lập trình viên được giao đổi tên một cột trong báo cáo doanh thu. Từ màn hình, họ lần theo `MonthlyReportScreen` sang `RevenueReportRelay`, rồi sang `RevenueReportFormatter`. Họ phát hiện ba phương thức trong `RevenueReportRelay` chỉ gọi phương thức tương ứng trên `RevenueReportFormatter`, giữ nguyên tham số, giá trị trả về và cách ném lỗi. Lớp trung gian không kiểm tra hợp đồng, không quản lý vòng đời và cũng không chọn implementation khác. Người đọc phải đi thêm một bước nhưng không học được khái niệm mới nào.

Đó là một ứng viên của **Middle Man** (*trung gian dư thừa*): lớp hoặc thành phần dành phần lớn trách nhiệm để **ủy quyền/chuyển tiếp** sang đối tượng khác mà không tạo đủ giá trị thiết kế. Vấn đề không phải việc sử dụng delegation; delegation là kỹ thuật tốt để tách trách nhiệm. Vấn đề là **tầng chuyển tiếp không còn phục vụ một ranh giới, invariant, hợp đồng hay ý định có thể giải thích**.

Ngược lại, một lớp chỉ có vài dòng nhưng kiểm tra quyền, chuyển đổi API V1, bao transaction hoặc cách ly thư viện bên ngoài có thể rất đáng giữ. Vì vậy, **nhận diện Middle Man phải dựa vào giá trị của tầng trung gian**, không chỉ đếm số method hay độ dài class.

Bài thuộc chương **Trung gian dư thừa** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module rèn nhận diện các code smell như **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, kiểm chứng bằng ngữ cảnh, test và chỉ số rồi mới chọn refactoring. Bài này tập trung vào **cách nhận diện lớp chỉ chuyển tiếp lời gọi**, tìm bằng chứng về việc tầng đó có hoặc không có trách nhiệm riêng, và chọn cách đơn giản hóa an toàn.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện những phương thức chỉ **forward** cùng tham số, giá trị trả về và lỗi cho một collaborator.
2. Phân biệt **Middle Man** với **Facade, Adapter, Proxy, Decorator, port hạ tầng và application service** có giá trị.
3. Truy vết một đường gọi từ caller đến hành vi thật, đánh giá chi phí đọc hiểu và các điểm phải sửa.
4. Dùng **Remove Middle Man, Inline Class hoặc Inline Function** khi hợp đồng cho phép, thay vì xóa lớp máy móc.
5. Kiểm chứng bằng test kết quả, lỗi, side effect, thứ tự và scope dependency; tránh làm lộ hạ tầng hoặc phá public API.
6. Biết khi nào **giữ tầng trung gian** để bảo vệ trách nhiệm, và khi nào chỉ cần giảm forwarding nhưng vẫn giữ ranh giới.

## 1. Middle Man là gì?

**Middle Man** là code smell khi một đối tượng có rất ít hành vi của riêng mình mà chủ yếu chuyển yêu cầu đến đối tượng khác. Một phương thức đơn giản:

~~~typescript
class ProductInfoRelay {
  constructor(private readonly catalog: ProductCatalog) {}

  getTitle(productId: string): string {
    return this.catalog.getTitle(productId);
  }
}
~~~

chưa chắc đã sai. Cần hỏi: **Vì sao `ProductInfoRelay` tồn tại?** Nó có bảo vệ API ổn định? Đóng vai trò port/adapter? Kiểm tra quyền? Che một thư viện biến động? Cấu hình dependency? Hay chỉ có tên khác để gọi cùng một method?

Định nghĩa thực dụng:

> Tầng trung gian đáng nghi khi chi phí phải đọc, sửa, cấu hình và test nó **lớn hơn giá trị về ranh giới, hợp đồng và tính ổn định mà nó thực sự cung cấp**.

Không cần một ngưỡng tuyệt đối như “80% method ủy quyền thì là smell”. Một **Decorator** đúng nghĩa có thể ủy quyền phần lớn method nhưng thêm tracing hoặc giới hạn quyền ở các điểm quan trọng. Một **Facade** có thể phần lớn chỉ chuyển tiếp nhưng là public contract đã có client bên ngoài. Ngược lại, một class chỉ có **một method** mà không mang trách nhiệm vẫn có thể là một tầng dư.

### 1.1. Ví dụ một method chuyển tiếp thuần

~~~typescript
class AccountNameBridge {
  constructor(private readonly account: Account) {}

  getDisplayName(): string {
    return this.account.getDisplayName();
  }
}
~~~

Với giả định `AccountNameBridge` **chỉ dùng nội bộ**, không thuộc API public, không che dependency hay chứa policy, caller có thể gọi `account.getDisplayName()` trực tiếp. Nhưng nếu `AccountNameBridge` là hợp đồng mà plugin ngoài đã dựa vào, việc xóa nó sẽ là **breaking change**. Hình thức method giống nhau không đủ để quyết định.

### 1.2. Middle Man không đồng nghĩa mọi delegation đều xấu

Delegation cho phép một đối tượng giao nhiệm vụ cho đối tượng chịu trách nhiệm tốt hơn. Chẳng hạn, `CheckoutService` gọi `paymentGateway.charge()` để thực hiện giao dịch thanh toán. Một tầng `PaymentGateway` có thể bảo vệ miền khỏi SDK của nhà cung cấp ngay cả khi hiện chỉ có **một implementation**. Đó là **ranh giới dependency thật**, không tự động là Middle Man.

Trong khi đó, một lớp `PaymentProcessorManager` có cùng chữ ký với `PaymentGateway`, chỉ gọi tiếp và không bổ sung giá trị, có thể mới là tầng cần xem xét. Hãy phân biệt **hợp đồng cần thiết** với **lớp bọc tên khác nhưng không thêm chức năng**.

## 2. Dấu hiệu nhận diện qua mã nguồn

| Quan sát | Vì sao đáng điều tra? | Điều phải xác minh |
| --- | --- | --- |
| Nhiều method có dạng `return delegate.x(args)` | Class gần như không có logic riêng | Có che hợp đồng, quản lý lỗi hoặc dependency scope không? |
| Tên các method gần như trùng với delegate | Tầng có thể chỉ đổi tên | Việc đổi tên có tạo ngôn ngữ miền hoặc compatibility value không? |
| Constructor chỉ nhận một collaborator và mọi method đều gọi nó | Có thể chỉ tăng một bước điều hướng | Collaborator có phải chi tiết hạ tầng cần giấu không? |
| Mọi sửa nhỏ phải cập nhật chữ ký ở hai class | Tạo change propagation và test/mocks | Có hợp đồng public cần được giữ ổn định không? |
| Caller phải tạo factory → relay → delegate để dùng một thao tác thuần | Tăng chi phí wiring và onboarding | Factory có thực sự xử lý lifecycle, scope hoặc config không? |
| Tầng trung gian không làm validation, mapping, policy hay side effect | Không có trách nhiệm riêng thấy được | Có cross-cutting behavior từ annotation, decorator hoặc middleware không? |
| Lớp chỉ tồn tại để “future proof” mà chưa có biến thể | Có thể là Speculative Generality | Có extension point đã cam kết hay plugin ngoài không? |
| Debug stack đi qua nhiều hàm forward-only | Tăng thời gian lần theo behavior | Có giá trị tracing, metrics hoặc boundary cần giữ không? |

**Tìm mọi đường hành vi**, không chỉ body một method. Một class có method forward một dòng có thể dùng interceptor ở runtime, được tạo qua DI container với scope đặc biệt, hoặc triển khai một API ổn định. Tháo bỏ tầng đó mà không kiểm tra có thể xóa luôn một trách nhiệm **không thể hiện bằng vài dòng TypeScript**.

### 2.1. Truy vết người sở hữu hành vi

Với mỗi method đáng nghi, ghi rõ:

1. **Caller là ai?** HTTP controller, CLI, job, batch, plugin, SDK hay module nội bộ?
2. **Nó ủy quyền cho ai?** Domain object, service hạ tầng, adapter, cache hay thư viện ngoài?
3. **Có chuyển đổi gì không?** Input, output, lỗi, authorization, logging, transaction, retry, null/default?
4. **Có tạo một ranh giới cần thiết không?** Public API, layer boundary, anti-corruption layer, DI port?
5. **Nếu bỏ nó, caller sẽ biết điều gì mới?** Field nội bộ, ORM entity, SQL, SDK vendor, provider config?
6. **Ai có trách nhiệm duy trì nó?** Một owner chung hay nhiều nhóm deploy/đổi hợp đồng riêng?

Nếu câu trả lời là “caller nội bộ sẽ gọi đúng collaborator cũ, không lộ chi tiết nào mới, không mất bất kỳ hợp đồng hoặc policy nào”, khả năng lớp đang là **Middle Man dư thừa** khá cao.

## 3. Một ví dụ xuyên suốt: lớp chuyển tiếp báo cáo doanh thu

Giả sử một ứng dụng nội bộ cần tạo nội dung hiển thị báo cáo từ danh sách doanh thu đã được kiểm tra. Các thao tác là **hàm thuần, không ghi dữ liệu, không gửi mạng và không có quyền truy cập người dùng riêng trong lớp formatter**.

Hợp đồng minh họa:

- Mỗi hàng có ngày ISO `YYYY-MM-DD` và số tiền nguyên VND không âm.
- `renderCsv()` trả header `day,total_vnd` và các hàng đúng thứ tự.
- `summary()` trả số hàng và tổng VND.
- `title()` trả tiêu đề theo tháng nhận vào.
- Các thao tác format được gọi bởi một màn hình báo cáo nội bộ.

Đây là ví dụ có phạm vi cố ý hẹp để cô lập vấn đề Middle Man. Hệ thống thật cần validate dữ liệu tại ranh giới, dùng CSV escaping cho trường có dấu phẩy/quote/newline, xử lý quyền tải báo cáo và kiểm soát overflow theo hợp đồng. Bài này không giả định rằng việc bỏ relay có thể thay thế các lớp bảo mật ấy.

### 3.1. Formatter giữ hành vi thật

~~~typescript
type RevenueRow = Readonly<{
  dayIso: string;
  totalVnd: number;
}>;

type RevenueSummary = Readonly<{
  rowCount: number;
  totalVnd: number;
}>;

class RevenueReportFormatter {
  renderCsv(rows: readonly RevenueRow[]): string {
    const dataRows = rows.map(
      row => row.dayIso + "," + row.totalVnd
    );
    return ["day,total_vnd", ...dataRows].join("\n");
  }

  summary(rows: readonly RevenueRow[]): RevenueSummary {
    return {
      rowCount: rows.length,
      totalVnd: rows.reduce((sum, row) => sum + row.totalVnd, 0)
    };
  }

  title(monthIso: string): string {
    return "Doanh thu tháng " + monthIso;
  }
}
~~~

Lớp `RevenueReportFormatter` ở đây là nơi có **hành vi cần thiết**: format, tổng hợp và đặt tiêu đề. Nó chưa có dependency hạ tầng. Đầu vào đã được kiểm tra theo giả định bài; nếu VND có thể vượt `Number.MAX_SAFE_INTEGER`, cần representation và kiểm chứng precision thích hợp trước khi tính tổng.

### 3.2. Relay chỉ chuyển tiếp cùng tham số và kết quả

~~~typescript
class RevenueReportRelay {
  constructor(private readonly formatter: RevenueReportFormatter) {}

  csv(rows: readonly RevenueRow[]): string {
    return this.formatter.renderCsv(rows);
  }

  summary(rows: readonly RevenueRow[]): RevenueSummary {
    return this.formatter.summary(rows);
  }

  title(monthIso: string): string {
    return this.formatter.title(monthIso);
  }
}
~~~

Ba method của `RevenueReportRelay`:

- Không chuyển đổi dữ liệu theo hợp đồng khác.
- Không kiểm tra quyền, validation hoặc áp chính sách.
- Không catch/re-map exception.
- Không cache, retry, ghi audit hoặc quản lý transaction.
- Không chọn delegate khác theo runtime.
- Không làm hàm format dễ test hơn: formatter đã tự chứa logic thuần.

Nếu lớp này **chỉ dùng nội bộ, không có consumer ngoài hoặc annotation có hiệu lực**, nó là ứng viên Middle Man mạnh. Nó thêm một nơi phải duy trì chữ ký method mà không bảo vệ điều gì mới.

### 3.3. Caller phải đi qua relay

~~~typescript
type MonthlyReportView = Readonly<{
  title: string;
  csv: string;
  summary: RevenueSummary;
}>;

class MonthlyReportScreen {
  constructor(private readonly relay: RevenueReportRelay) {}

  build(
    monthIso: string,
    rows: readonly RevenueRow[]
  ): MonthlyReportView {
    return {
      title: this.relay.title(monthIso),
      csv: this.relay.csv(rows),
      summary: this.relay.summary(rows)
    };
  }
}

const formatter = new RevenueReportFormatter();
const relay = new RevenueReportRelay(formatter);
const screen = new MonthlyReportScreen(relay);
const view = screen.build("2026-12", [
  { dayIso: "2026-12-01", totalVnd: 250_000 },
  { dayIso: "2026-12-02", totalVnd: 350_000 }
]);
~~~

Để tìm nơi thay header CSV, người đọc đi:

~~~text
MonthlyReportScreen.build()
  -> RevenueReportRelay.csv()
     -> RevenueReportFormatter.renderCsv()
        -> dữ liệu thực sự được định dạng
~~~

Tên `Relay` ở đây phản ánh chính xác việc nó chỉ chuyển tiếp; trong code thật class có thể được đặt tên `Service`, `Manager`, `Helper`, `Facade`, `Coordinator` hoặc `Provider`. **Tên không quyết định smell**. Cần đọc **trách nhiệm thật và hợp đồng của class**.

### 3.4. Tách “trách nhiệm” khỏi “số lớp”

| Thành phần | Trách nhiệm trong ví dụ | Điều được thêm vào bởi nó |
| --- | --- | --- |
| `RevenueReportFormatter` | Thực hiện format và tính summary | Hành vi cần dùng |
| `MonthlyReportScreen` | Tổng hợp một view cho màn hình | Đặt tên và shape `MonthlyReportView` |
| `RevenueReportRelay` | Gọi cùng các method của formatter | Một bước điều hướng và một dependency wiring |

Với giả định **không có API công khai, policy hay khác biệt lifecycle**, relay không tạo ra trách nhiệm riêng. Việc xóa nó có thể làm hệ thống **ít khái niệm hơn** mà vẫn giữ hai trách nhiệm có ý nghĩa.

## 4. Khi đủ bằng chứng, Remove Middle Man đơn giản ra sao?

Một phương án là để `MonthlyReportScreen` phụ thuộc **trực tiếp** vào `RevenueReportFormatter`:

~~~typescript
class MonthlyReportScreen {
  constructor(private readonly formatter: RevenueReportFormatter) {}

  build(
    monthIso: string,
    rows: readonly RevenueRow[]
  ): MonthlyReportView {
    return {
      title: this.formatter.title(monthIso),
      csv: this.formatter.renderCsv(rows),
      summary: this.formatter.summary(rows)
    };
  }
}

const formatter = new RevenueReportFormatter();
const screen = new MonthlyReportScreen(formatter);
const view = screen.build("2026-12", [
  { dayIso: "2026-12-01", totalVnd: 250_000 },
  { dayIso: "2026-12-02", totalVnd: 350_000 }
]);
~~~

**Điều được thay đổi** là đường gọi và cách wiring: screen không cần một object chỉ chuyển tiếp. **Điều không được thay đổi** là nội dung CSV, phép tổng hợp, tiêu đề, thứ tự thao tác và loại lỗi từ formatter.

Không có nghĩa `MonthlyReportScreen` phải biết chi tiết của mọi thư viện định dạng hoặc tất cả database model. Trong ví dụ, formatter đã là một **API có ý nghĩa ở cùng ranh giới trình bày**. Nếu bỏ relay khiến màn hình phải tự gọi driver SQL hoặc SDK vendor, đó lại là dấu hiệu đang **xóa nhầm một boundary**.

### 4.1. Không cần xóa class ngay nếu có nhiều consumer

Nếu caller khác vẫn dùng `RevenueReportRelay` và cần chuyển từng bước, có thể:

1. Chuyển một caller nội bộ sang formatter.
2. Chạy test behavior và kiểm tra wiring.
3. Chuyển các caller còn lại.
4. Chỉ xóa relay khi **không còn consumer và không có hợp đồng public/dynamic lookup**.

Nếu relay đã là **API của SDK**, có thể cần giữ compatibility adapter và deprecation/versioning; khi đó việc xóa ngay không phải “refactor chỉ đổi cấu trúc” nữa.

### 4.2. Đừng biến việc bỏ relay thành thay đổi chính sách

Khi đổi `this.relay.csv(rows)` thành `this.formatter.renderCsv(rows)`, không đồng thời đổi thứ tự dòng, làm tròn tiền, định dạng ngày hay cơ chế error mapping. Nếu formatter trước đây có bug, ghi nhận bug và test theo hợp đồng; đừng trộn việc sửa bug với việc bỏ tầng chuyển tiếp khiến khó tìm nguyên nhân.

## 5. Cách phân biệt Middle Man với Facade, Adapter, Proxy, Decorator

Các pattern có thể trông rất giống nhau trong một số method. Điểm phân biệt là **lý do tồn tại được kiểm chứng của tầng trung gian**.

| Vai trò | Giá trị có thể tạo | Vì sao không nên xóa chỉ vì forward? |
| --- | --- | --- |
| **Facade** | Cung cấp API ổn định, dễ dùng cho một subsystem phức tạp | Giảm coupling vào nhiều collaborator và bảo vệ public contract |
| **Adapter / Anti-corruption Layer** | Chuyển giao thức, kiểu dữ liệu, lỗi, đơn vị, schema hoặc vendor model | Ngăn domain phụ thuộc chi tiết bên ngoài |
| **Proxy** | Trì hoãn tải, kiểm soát quyền, cache, remote access hoặc lifecycle | Quản lý hành vi tại ranh giới truy cập |
| **Decorator** | Thêm logging, metrics, tracing, retry có chính sách | Bổ sung cross-cutting concern có mục đích |
| **Port/interface** | Tách nghiệp vụ khỏi adapter lưu trữ, thanh toán, clock | Giữ hướng phụ thuộc và khả năng thay dependency |
| **Application service** | Điều phối use case, phân quyền, transaction, gọi repository | Quyết định thứ tự và phạm vi tác vụ nghiệp vụ |
| **Middle Man dư thừa** | Chuyển cùng lời gọi mà không tạo hợp đồng hoặc trách nhiệm riêng | Chỉ tăng tầng gọi, nơi sửa chữ ký và test doubles |

Đây là **những vai trò thiết kế**, không phải quy tắc “hễ class tên Facade thì đúng”. Một `SomethingFacade` không còn che subsystem, không có API ổn định hoặc behavior riêng có thể trở thành Middle Man sau khi hệ thống thay đổi.

### 5.1. Facade có thể mỏng nhưng vẫn che được độ phức tạp

~~~typescript
interface StockPort {
  isAvailable(sku: string, quantity: number): Promise<boolean>;
}

interface PricePort {
  totalVnd(sku: string, quantity: number): Promise<number>;
}

class ProductOfferFacade {
  constructor(
    private readonly stock: StockPort,
    private readonly prices: PricePort
  ) {}

  async availableOffer(
    sku: string,
    quantity: number
  ): Promise<{ available: boolean; totalVnd: number }> {
    const available = await this.stock.isAvailable(sku, quantity);
    const totalVnd = await this.prices.totalVnd(sku, quantity);
    return { available, totalVnd };
  }
}
~~~

`ProductOfferFacade` ghép kết quả từ **hai dependency** thành một contract có nghĩa. Dù ngắn, nó không chỉ chuyển tiếp cùng một method. Tuy nhiên, trong hệ thống thật cần hỏi: tồn kho và giá có phải snapshot cùng thời điểm không, có cần kiểm tra quyền, cache, transaction hoặc cách xử lý khi một service lỗi không? Độ dài ngắn không xác nhận facade đúng nếu ý nghĩa kết quả chưa được xác định.

### 5.2. Adapter mỏng nhưng bảo vệ hợp đồng API

~~~typescript
type InvoiceResponseV1 = Readonly<{
  invoice_id: string;
  total_vnd: number;
}>;

type InvoiceSnapshot = Readonly<{
  id: string;
  totalVnd: number;
}>;

function toInvoiceResponseV1(
  invoice: InvoiceSnapshot
): InvoiceResponseV1 {
  return {
    invoice_id: invoice.id,
    total_vnd: invoice.totalVnd
  };
}
~~~

Hàm chuyển đổi chỉ vài dòng nhưng giữ **tên trường public API V1**. Xóa adapter và trả trực tiếp `InvoiceSnapshot` sẽ đổi `invoice_id` thành `id`, `total_vnd` thành `totalVnd`. Đó là **breaking change** nếu client phụ thuộc schema cũ. Không nên đánh đồng mapper ngắn với Middle Man.

### 5.3. Proxy mỏng nhưng bảo vệ quyền truy cập

~~~typescript
type UserContext = Readonly<{
  userId: string;
  tenantId: string;
}>;

interface InvoiceRepository {
  findById(invoiceId: string): Promise<InvoiceSnapshot | null>;
}

interface InvoiceAuthorizer {
  assertCanView(
    user: UserContext,
    invoiceId: string
  ): Promise<void>;
}

class AuthorizedInvoiceReader {
  constructor(
    private readonly auth: InvoiceAuthorizer,
    private readonly repo: InvoiceRepository
  ) {}

  async findById(
    user: UserContext,
    invoiceId: string
  ): Promise<InvoiceSnapshot | null> {
    await this.auth.assertCanView(user, invoiceId);
    return this.repo.findById(invoiceId);
  }
}
~~~

Tầng này có method ngắn, phần cuối forward sang repository, nhưng **kiểm tra quyền trước khi đọc**. Bỏ nó và cho caller dùng `repo.findById()` trực tiếp có thể bỏ qua authorization. Trong ứng dụng thật, việc kiểm tra quyền còn phải gắn đúng **tenant, quan hệ sở hữu, bản ghi được trả và mọi truy vấn**, và cần test bảo vệ quyền ở ranh giới dữ liệu; ví dụ không thay thế thiết kế bảo mật hoàn chỉnh.

**Nguyên tắc:** Một lần chuyển tiếp có thêm **một kiểm soát bắt buộc** có thể đáng giữ hơn cả hàng chục dòng tính toán khác.

## 6. Chỉ số nhận diện: forwarding ratio hữu ích nhưng không quyết định

Một phép đo sơ bộ:

\[
R_{\text{forward}} =
\frac{\text{số method chỉ chuyển tiếp lời gọi}}
{\text{tổng số method có hành vi}}
\]

Trong ví dụ `RevenueReportRelay`, cả ba method đều thuần forward nên `R_forward = 3/3 = 100\%`. Đây là **tín hiệu**, không phải ngưỡng tự động yêu cầu xóa class.

### 6.1. Thế nào là “thuần forwarding”?

Một method là **thuần forwarding trong phạm vi phân tích** nếu nó:

- Gọi một delegate tương ứng mà không thực hiện quyết định mới.
- Giữ nguyên ý nghĩa tham số và giá trị trả về.
- Không xử lý lỗi, logging có yêu cầu, transaction hoặc authorization.
- Không biến đổi đơn vị, DTO, schema hoặc policy.
- Không che một hợp đồng public/DI boundary quan trọng ngoài body.

Một method chỉ:

~~~typescript
interface StatusReader {
  getStatus(id: string): string;
}

class StatusRelay {
  constructor(private readonly delegate: StatusReader) {}

  getStatus(id: string): string {
    return this.delegate.getStatus(id);
  }
}
~~~

có thể là forwarding, **nhưng trước khi đếm phải kiểm tra decorator, interceptor, dynamic proxy, middleware và cơ chế DI** đang tác động vào lời gọi nếu framework có dùng. Chỉ đọc body source có thể bỏ sót giá trị thiết kế.

### 6.2. Các tín hiệu cần đặt cạnh nhau

| Tín hiệu | Nó gợi ý điều gì? | Không tự chứng minh |
| --- | --- | --- |
| Tỷ lệ method forward-only cao | Class có ít logic riêng | Tầng không có hợp đồng public hoặc cross-cutting value |
| Constructor chỉ giữ một delegate | Có thể là wrapper không cần thiết | Delegate không phải vendor SDK cần che |
| Nhiều file phải sửa khi đổi chữ ký | Chi phí change propagation | Việc giữ API cũ không cần thiết |
| Test chủ yếu xác nhận “gọi method tương ứng” | Test tập trung vào wiring hơn behavior | Wiring không phải contract quan trọng |
| Stack trace qua nhiều lớp chuyển tiếp | Chi phí debug/đọc hiểu tăng | Các tầng không có chức năng tracing |
| Không có caller ngoài hoặc plugin đăng ký | Giảm chi phí xóa nội bộ | Không có dynamic/reflection access chưa phát hiện |
| Có ranh giới domain → infrastructure | Có lý do giữ một port/adapter | Mọi wrapper tại ranh giới đều đúng |
| Có auth/transaction/versioning | Tầng có trách nhiệm cần bảo vệ | Việc triển khai hiện tại đã đủ chính xác và an toàn |

Để đánh giá đúng, có thể lấy một **thay đổi thật** — chẳng hạn đổi tiêu đề CSV hoặc thêm một field trả về — và lần theo số điểm phải mở, số nơi phải cập nhật và khả năng làm hỏng consumer. **Thời gian đọc/sửa thật** đáng quan tâm hơn việc chỉ giảm số class.

### 6.3. Không đếm method getter/setter bằng một công thức cứng

Một lớp chỉ có accessor để bảo vệ invariant, hoặc một immutable value object, có thể là thiết kế hợp lệ. Một class có một method công khai nhưng chính method đó giữ transaction lớn cũng có giá trị. Công thức trên chỉ giúp **ưu tiên ứng viên review**, không thay thế việc xác định vai trò.

## 7. Remove Middle Man và Hide Delegate: hai hướng đều có chỗ đúng

**Remove Middle Man** là hướng để caller gọi trực tiếp collaborator thay vì đi qua các method ủy quyền không cần thiết. Nhưng có một hướng gần như đối nghịch là **Hide Delegate**, trong đó một đối tượng cố ý che quan hệ giữa các đối tượng bên trong để caller **không phải đi sâu vào cấu trúc**.

### 7.1. Remove Middle Man khi caller có thể biết delegate

~~~typescript
// Trước:
const reportCsv = relay.csv(rows);

// Sau, khi formatter là hợp đồng phù hợp với caller:
const reportCsv = formatter.renderCsv(rows);
~~~

Điều này ổn khi:

1. Caller và formatter thuộc **ranh giới phù hợp**.
2. Relay không bổ sung policy, side effect hoặc compatibility.
3. Không gây lộ implementation detail hay dependency thuộc tầng khác.
4. Đã xác định đầy đủ caller và đường tạo object.

### 7.2. Hide Delegate khi cần bảo vệ quan hệ nội bộ

~~~typescript
class Customer {
  constructor(private readonly account: LoyaltyAccount) {}

  availablePoints(): number {
    return this.account.availablePoints();
  }
}
~~~

Ở ví dụ này, `Customer.availablePoints()` cũng forward, nhưng nó **có thể có giá trị** nếu mục đích là để caller không phụ thuộc vào việc Customer đang giữ `LoyaltyAccount` bên trong. Nếu `Customer` sau này thay đổi cấu trúc membership, caller chỉ biết **khái niệm điểm khả dụng**, không biết đường `customer.getAccount().getPoints()`.

Ngược lại, nếu `Customer` có 40 method kiểu `accountX()`, `accountY()` chỉ chuyển tiếp và thực tế mọi caller cần thao tác trực tiếp với Account qua API ổn định, lớp có thể thành Middle Man quá mức. Cần cân bằng **che chi tiết cần che** và **không tái xuất toàn bộ API delegate vô ích**.

### 7.3. Tension cần giải bằng trách nhiệm, không bằng khẩu hiệu

| Câu hỏi | Nghiêng về Remove Middle Man | Nghiêng về Hide Delegate / giữ Facade |
| --- | --- | --- |
| Delegate là khái niệm caller nên biết? | Có | Không, là chi tiết cấu trúc |
| Lớp trung gian có public/consumer contract? | Không | Có |
| Thay delegate có buộc sửa caller khi bỏ lớp? | Không đáng kể | Có, ảnh hưởng nhiều consumer |
| Tầng có policy, auth, mapping hoặc lifecycle? | Không | Có |
| Đường gọi hiện tại buộc mỗi thay đổi sửa nhiều wrapper? | Có | Không, facade chủ ý ổn định |
| Tầng mới làm đường gọi dễ hiểu hơn hay khó hơn? | Khó hơn | Dễ hơn vì ẩn complexity |

Không có “mẫu chuẩn” áp dụng mọi nơi. **Cùng một method forward** có thể đáng giữ ở public API nhưng dư thừa trong internal UI module. Hãy dùng **hợp đồng và lý do thay đổi** để quyết định.

## 8. Khi nhiều wrapper nối tiếp nhau, bắt đầu từ đâu?

Một đường gọi có thể như sau:

~~~text
HTTP Controller
  -> ReportControllerService
    -> ReportFacade
      -> RevenueReportRelay
        -> RevenueReportFormatter
~~~

Nếu mỗi tầng chỉ chuyển tiếp `renderCsv(rows)`, người đọc phải mở năm file mới đến logic. Nhưng có thể:

- `HTTP Controller` map request/response và xác thực caller.
- `ReportControllerService` kiểm soát quyền/transaction của use case.
- `ReportFacade` là public SDK contract.
- `RevenueReportRelay` không làm gì.
- `RevenueReportFormatter` tạo nội dung.

Trong trường hợp đó **chỉ `RevenueReportRelay` là ứng viên mạnh**. Xóa toàn bộ chuỗi “vì đều mỏng” có thể đẩy xác thực vào formatter và buộc domain biết HTTP.

### 8.1. Ma trận “giá trị của từng tầng”

| Tầng | Trách nhiệm riêng xác minh được? | Quyết định gợi ý |
| --- | --- | --- |
| Controller | Parse request, trả đúng HTTP schema/status | Giữ boundary HTTP |
| Application service | Authorization, use case, transaction nếu có | Giữ hoặc đơn giản hóa phần forwarding thừa |
| Facade public | Chống breaking API cho client bên ngoài | Giữ cho tới khi có migration/version plan |
| Relay nội bộ | Không có policy, contract hay lifecycle | Cân nhắc bỏ |
| Formatter | Quy tắc tạo CSV và summary | Giữ hành vi ở đúng nơi |

**Chẩn đoán từng tầng độc lập.** Bỏ một relay không có nghĩa mọi tầng forwarding còn lại phải được xóa. Một hệ thống có thể giảm số class mà tăng **coupling hoặc độ rủi ro** nếu làm lộ ranh giới bên ngoài.

### 8.2. Tránh thay một lớp chuyển tiếp bằng một lớp chuyển tiếp khác

~~~typescript
// Trước: ReportRelay chỉ gọi ReportFormatter.
// Sau sai: ReportDelegationManager lại chỉ gọi ReportFormatter.
~~~

Đổi tên `Relay` thành `Manager`, chuyển method sang một base class hoặc dựng factory trả cùng delegate không giải quyết nguyên nhân. Phải **xóa bước không mang giá trị**, hoặc bổ sung một trách nhiệm thật nếu kiến trúc cần giữ ranh giới.

## 9. Kiểm thử: bảo vệ hợp đồng khi bỏ lớp trung gian

Một refactor **Remove Middle Man** thường không thay đổi thuật toán. Nhưng khi đổi wiring, có thể vô tình đổi input, thứ tự gọi, exception, scope hoặc consumer API. Cần test những điều có thể bị ảnh hưởng, không chỉ test “đã xóa file”.

### 9.1. Fixture độc lập cho nội dung báo cáo

Ví dụ Vitest, giả định các kiểu và class ở mục 3–4 đã được import:

~~~typescript
import { describe, expect, it } from "vitest";

describe("MonthlyReportScreen", () => {
  it("giữ cùng view đã cam kết", () => {
    const formatter = new RevenueReportFormatter();
    const screen = new MonthlyReportScreen(formatter);

    const result = screen.build("2026-12", [
      { dayIso: "2026-12-01", totalVnd: 250_000 },
      { dayIso: "2026-12-02", totalVnd: 350_000 }
    ]);

    expect(result).toEqual({
      title: "Doanh thu tháng 2026-12",
      csv:
        "day,total_vnd\n" +
        "2026-12-01,250000\n" +
        "2026-12-02,350000",
      summary: { rowCount: 2, totalVnd: 600_000 }
    });
  });

  it("giữ kết quả với danh sách rỗng", () => {
    const screen = new MonthlyReportScreen(
      new RevenueReportFormatter()
    );

    expect(screen.build("2026-11", [])).toEqual({
      title: "Doanh thu tháng 2026-11",
      csv: "day,total_vnd",
      summary: { rowCount: 0, totalVnd: 0 }
    });
  });
});
~~~

Expected fixture được viết **độc lập theo hợp đồng**, không lấy từ một `MonthlyReportScreen` cũ rồi coi output cũ chắc chắn đúng. So sánh trước/sau cũng hữu ích cho characterization, nhưng hai đường gọi có thể cùng sai một quy tắc. Cần fixture nghiệp vụ cho phần kết quả quan trọng.

### 9.2. Bảo toàn thứ tự và số lần gọi collaborator

Một lớp trung gian đôi khi không thuần forwarding như ta tưởng: nó có thể đặt lại tham số mặc định, thực hiện retry hoặc gọi method thêm lần nữa. Nếu hợp đồng của caller cần biết thứ tự, hãy dùng mock/spy để bảo vệ.

~~~typescript
import { expect, it, vi } from "vitest";

it("gọi formatter đúng một lần cho mỗi phần của view", () => {
  const formatter = new RevenueReportFormatter();
  const titleSpy = vi.spyOn(formatter, "title");
  const csvSpy = vi.spyOn(formatter, "renderCsv");
  const summarySpy = vi.spyOn(formatter, "summary");
  const rows: RevenueRow[] = [
    { dayIso: "2026-12-01", totalVnd: 250_000 }
  ];

  new MonthlyReportScreen(formatter).build("2026-12", rows);

  expect(titleSpy).toHaveBeenCalledOnce();
  expect(titleSpy).toHaveBeenCalledWith("2026-12");
  expect(csvSpy).toHaveBeenCalledOnce();
  expect(csvSpy).toHaveBeenCalledWith(rows);
  expect(summarySpy).toHaveBeenCalledOnce();
  expect(summarySpy).toHaveBeenCalledWith(rows);
});
~~~

Test này bảo vệ số lần gọi trong ví dụ, **không thay thế test kết quả**. Khi các method không có side effect và không có yêu cầu thứ tự, việc test quá chi tiết wiring có thể làm test giòn; chỉ giữ assertion có giá trị khi refactor thay đổi cách điều phối.

### 9.3. Bảo toàn error semantics

~~~typescript
it("không nuốt hoặc đổi lỗi của formatter", () => {
  const formatter = new RevenueReportFormatter();
  const originalError = new Error("Formatter unavailable");

  vi.spyOn(formatter, "renderCsv").mockImplementation(() => {
    throw originalError;
  });

  const screen = new MonthlyReportScreen(formatter);
  let caught: unknown;
  try {
    screen.build("2026-12", []);
  } catch (error) {
    caught = error;
  }
  expect(caught).toBe(originalError);
});
~~~

Trong ví dụ relay cũ chỉ forward và không catch, bản mới ném lại **đúng object Error**; test dùng `toBe` để kiểm tra danh tính lỗi, thay vì chỉ so khớp thông điệp. Nhưng một adapter thực có thể chuyển lỗi thư viện sang lỗi miền, gắn retry policy hoặc che thông tin nhạy cảm. Nếu xóa nó, caller có thể lộ lỗi SQL/vendor hoặc trả HTTP status khác. Khi đó **không thể coi là refactor bảo toàn hợp đồng** nếu chưa thay cơ chế tương đương.

### 9.4. Test hệ thống và consumer nếu chạm ranh giới ngoài

| Bị ảnh hưởng | Cần kiểm tra thêm | Ví dụ |
| --- | --- | --- |
| Internal pure forwarding | Unit/contract tests, typecheck | Cùng CSV, title, summary và exception |
| Public SDK hoặc plugin | Consumer/compatibility tests, semver | Tên method, import, signature vẫn dùng được |
| HTTP facade | Route/status/body/error contract | `snake_case`, `null`, Content-Type, auth |
| Repository adapter | Integration test ORM/DB | Cùng transaction, dữ liệu, query permission |
| Lifecycle/DI | Integration test startup và scope | Không giữ request-scoped transaction trong singleton |
| Caching layer | Test invalidation, TTL, partition | Không đổi stale-data semantics ngoài hợp đồng |
| Retry/idempotency | Failure-path và side-effect tests | Không gọi charge/save trùng vì retry bị di chuyển |
| Event/logging/audit | Test/quan sát phù hợp với yêu cầu | Không bỏ mất audit bắt buộc |

Không cần tự động chạy toàn bộ test của một repository lớn chỉ để xóa wrapper thuần, nhưng **không được chỉ chạy unit test** nếu đang chạm public API, authorization, transaction hoặc runtime configuration.

## 10. Refactor an toàn theo từng bước

Một quy trình có thể kiểm tra và rollback:

1. **Xác định candidate:** lớp nào chỉ forward? Ghi từng method, collaborator và cách thay tên/tham số.
2. **Tìm toàn bộ caller:** sử dụng tĩnh, DI registration, dynamic lookup, plugin, public exports, test doubles, reflection nếu công nghệ liên quan.
3. **Lập bản đồ behavior phụ:** validation, policy, auth, tracing, error mapping, transaction, cache, scope và config; kiểm tra cả decorator/interceptor.
4. **Xác nhận ranh giới:** caller trực tiếp dùng delegate có đúng dependency direction không? Có lộ ORM/SDK/vendor detail không?
5. **Chụp hợp đồng:** input/output, exception, side effect, thứ tự, số lần gọi, HTTP/JSON/SQL contract và consumer.
6. **Viết characterization/contract tests:** test theo yêu cầu thật, gồm trường hợp thành công và lỗi phù hợp.
7. **Chuyển một caller nội bộ:** thay wrapper bằng delegate ở boundary cho phép, không thay thuật toán.
8. **Chuyển các caller còn lại:** giữ compatibility adapter cho public consumer nếu cần; không xóa một lượt khi chưa biết ai đang dùng.
9. **Đơn giản hóa wiring:** bỏ binding, factory hoặc mock chỉ thuộc lớp cũ; không động vào dependency khác không liên quan.
10. **Rà soát và đo kết quả:** call path có rõ hơn, số chỗ cần sửa khi đổi signature có giảm, test dễ đọc hơn không; có phát sinh message chain hoặc coupling mới không?

### 10.1. Hướng refactoring cụ thể

| Phát hiện | Kỹ thuật | Điều phải bảo vệ |
| --- | --- | --- |
| Class chỉ forward mọi method sang một object gần cùng trách nhiệm | **Remove Middle Man** | Caller không lộ implementation detail không nên biết |
| Wrapper class rất mỏng và chỉ dùng một nơi | **Inline Class** | Không làm class nhận trở thành Large Class |
| Helper chỉ gọi một helper khác không thêm ý nghĩa | **Inline Function** | Không nhân bản quy tắc hoặc đổi evaluation order |
| Wrapper base class không chứa hợp đồng cần thiết | **Collapse Hierarchy** khi đúng điều kiện | Public/protected API, subclass/plugin và state |
| Lớp mỏng nhưng có một invariant/policy quan trọng | **Giữ lớp hoặc tách phần forwarding dư** | Policy, authorization, transaction |
| Facade là public contract lâu dài | **Giữ compatibility adapter** và migration plan | Semver, consumer và lỗi/serialization |
| Lớp ngắn nhưng che nhiều dependency hạ tầng | **Giữ Facade/Adapter** | Hướng phụ thuộc, format, lifecycle |

Không phải lúc nào “xóa class” cũng là mục tiêu. Nếu một class có **hai method forward vô ích và một method mang policy thật**, có thể chỉ **bỏ hai method ủy quyền**, giữ phần policy có nghĩa và thiết kế lại cách caller sử dụng nó.

### 10.2. Nếu lớp trung gian đang cung cấp một contract công khai

Ví dụ một thư viện đã export `ReportRelay.csv(rows)` cho plugin bên ngoài. Có thể làm:

~~~typescript
class ReportRelayV1 {
  constructor(private readonly formatter: RevenueReportFormatter) {}

  // Adapter chuyển tiếp vẫn được giữ trong thời gian tương thích V1.
  csv(rows: readonly RevenueRow[]): string {
    return this.formatter.renderCsv(rows);
  }
}
~~~

Trong trường hợp này, method forward **đang có giá trị compatibility**. Việc giữ nó để khách hàng nâng cấp dần là quyết định có chủ đích, không phải thất bại trong việc “dọn hết Middle Man”. Chỉ khi không còn consumer, có migration và deprecation plan rõ, mới cân nhắc xóa public API.

## 11. Vì sao sửa Middle Man có thể tạo lỗi mới?

### 11.1. Expose chi tiết hạ tầng

~~~typescript
// Mục tiêu không phải đưa SQL repository thẳng vào controller
// nếu application service cũ đang kiểm soát quyền và transaction.
class InvoiceHttpController {
  constructor(private readonly repo: InvoiceRepository) {}
}
~~~

Controller trực tiếp nhận repository có thể phù hợp ở một kiến trúc nhỏ **chỉ khi** ranh giới quyền và use case khác đã được bảo vệ. Trong hệ thống nhiều tenant, việc bỏ service/adapter có thể khiến một route đọc dữ liệu không qua kiểm tra tenant. **Đừng xóa ranh giới quan trọng chỉ vì method bên trong ngắn.**

### 11.2. Thay đổi DI scope hoặc resource lifetime

Một factory có thể trả object theo request, transaction hoặc tenant. Nếu thay bằng singleton của delegate, ta có thể giữ **entity manager/transaction** qua nhiều request hoặc tái sử dụng cấu hình sai tenant. Cần đọc DI registration/scope của các bên liên quan trong phạm vi được phép và test runtime khi thay wiring.

### 11.3. Mất error mapping

Một adapter có thể chuyển lỗi `SqlUniqueConstraintError` thành `DuplicateInvoiceError` và không để client biết chi tiết database. Nếu chỉ nhìn đường gọi thành công rồi bỏ adapter, lỗi có thể thay kiểu/message và lộ thông tin hạ tầng.

### 11.4. Mất cache, retry, metrics hoặc audit

Một Decorator có thể gọi delegate sau khi kiểm tra cache hoặc ghi audit. Phần cuối method trông giống forwarding nhưng tầng ấy có **hành vi phụ**. Một số cross-cutting concern được kích hoạt bởi annotation/interceptor chứ không thể thấy ngay trong body, càng phải xác minh.

### 11.5. Tạo Message Chains và Feature Envy

~~~typescript
// Sau refactor sai: caller phải biết quá sâu object graph.
const city = order.getCustomer().getProfile().getAddress().getCity();
~~~

Nếu trước đây một facade cung cấp `order.shippingCity()` để che cấu trúc, bỏ nó có thể tạo **Message Chains** hoặc **Feature Envy**. Cần giữ API có nghĩa của chủ sở hữu dữ liệu hoặc cung cấp snapshot hợp lý; không để caller đi sâu vào nội bộ chỉ vì muốn giảm một method.

### 11.6. Gộp mọi tầng thành một God Class

Một chiến dịch “bỏ trung gian” có thể gom formatter, controller, authorization, SQL và logging vào một class duy nhất. Số file giảm nhưng xuất hiện **Large Class** và **Long Method**. Đánh giá kết quả theo **trách nhiệm và chi phí thay đổi**, không theo số class ít nhất.

## 12. Middle Man liên hệ thế nào với các code smell khác?

| Smell | Mối liên hệ | Câu hỏi chẩn đoán riêng |
| --- | --- | --- |
| **Speculative Generality** | Factory/interface/relay được xây cho tương lai chưa có | Có consumer, biến thể hoặc hợp đồng thật biện minh không? |
| **Lazy Element** | Một class quá nhỏ không tạo đủ giá trị | Nó có invariant, API boundary hay policy riêng không? |
| **Inappropriate Intimacy** | Bỏ relay có thể làm caller phụ thuộc sâu chi tiết delegate | Ranh giới dữ liệu nào cần che? |
| **Feature Envy** | Caller sau khi bỏ lớp có thể đọc nhiều field của object khác | Hành vi cần chuyển về owner hay chỉ thay đường gọi? |
| **Message Chains** | Caller phải đi qua `a.b.c.d` để đến dữ liệu | Có cần Hide Delegate hoặc API có nghĩa không? |
| **Long Method** | Dồn behavior về một nơi có thể làm hàm quá dài | Có thể giữ helper/class đúng trách nhiệm không? |
| **Large Class** | Xóa wrapper rồi nhét IO, policy, format vào một class | Class mới có nhiều lý do thay đổi không? |
| **Duplicate Code** | Bỏ relay sai cách có thể copy logic delegate vào các caller | Có dùng chung một implementation thật không? |
| **Shotgun Surgery** | Một chữ ký phải sửa ở nhiều forwarding layer | Có bằng chứng lịch sử nhiều điểm sửa bắt buộc không? |
| **Data Class** | Một lớp dữ liệu có các wrapper chỉ để đọc getter | Có invariant hoặc mapper thật cần tồn tại không? |

Một lớp có thể vừa là **Lazy Element** vừa là **Middle Man** nếu nó không làm gì ngoài chuyển một lời gọi. Nhưng không nên suy rằng mọi wrapper mỏng đều là smell: phân biệt trách nhiệm kỹ thuật, trách nhiệm nghiệp vụ và hợp đồng ngoài.

### 12.1. Sự khác nhau giữa Middle Man và Feature Envy

**Middle Man** tập trung vào việc **một class không làm nhiều ngoài ủy quyền**. **Feature Envy** tập trung vào việc **một method đọc và xử lý quá nhiều dữ liệu của class khác**, có thể đang quyết định quy tắc ở sai chủ sở hữu.

Ví dụ:

~~~typescript
// Middle Man candidate:
return this.catalog.getPrice(productId);

// Feature Envy candidate:
if (account.active && account.points >= pointsToRedeem) {
  account.points -= pointsToRedeem;
}
~~~

Hai ví dụ có thể liên quan trong một kiến trúc, nhưng **không thể hoán đổi chẩn đoán**. Xóa một Middle Man không tự giải quyết rule bị đặt sai ở lớp khác.

## 13. Phương pháp đánh giá một lớp chỉ chuyển tiếp: tình huống A/B

Hãy lập **sổ bằng chứng** cho hai lớp cùng có method một dòng:

| Yếu tố | `RevenueReportRelay` nội bộ | `AuthorizedInvoiceReader` |
| --- | --- | --- |
| Có forward method không? | Có, toàn bộ | Có một bước gọi repository sau khi auth |
| Có policy/invariant bắt buộc? | Không trong giả định | Có, kiểm tra quyền xem hóa đơn |
| Có chuyển đổi hợp đồng? | Không | Có thể có UserContext/authorization boundary |
| Có thể cho caller gọi delegate trực tiếp? | Có, nếu cùng presentation layer | Không nếu bỏ qua security boundary |
| Xóa có nguy cơ breaking API? | Không nếu không consumer ngoài | Có thể có, cần xác minh contract |
| Hướng quyết định | Cân nhắc Remove Middle Man | Giữ boundary, test quyền và side effect |

Chẩn đoán dùng **giả định có điều kiện**. Nếu phát hiện relay thực sự là API cho plugin, cần chuyển đánh giá sang compatibility. Nếu `AuthorizedInvoiceReader` chỉ gọi một authorizer giả và không ràng buộc truy vấn theo tenant, việc giữ class không tự làm nó an toàn — phải kiểm chứng **cơ chế phân quyền thực tế**.

### 13.1. Một mẫu quyết định ngắn

~~~text
Ứng viên: RevenueReportRelay

Đường gọi:
- MonthlyReportScreen -> RevenueReportRelay -> RevenueReportFormatter

Quan sát:
- 3/3 method chỉ chuyển cùng tham số và trả cùng kết quả
- Không validation, policy, auth, cache, mapping hoặc transaction
- Chỉ dùng nội bộ và không có public/dynamic consumer (đã xác minh)

Giả thuyết:
- Relay không thêm trách nhiệm; tăng một bước điều hướng
- Cần cập nhật chữ ký ở hai tầng khi đổi formatter

Phương án:
- Cho MonthlyReportScreen phụ thuộc RevenueReportFormatter
- Chuyển call site và bỏ registration/wiring của relay

Kiểm chứng:
- Fixture CSV, summary, title và empty data
- Lỗi formatter và số lần gọi không đổi
- Typecheck, build/wiring tests theo phạm vi

Không được tự làm:
- Bỏ HTTP authorization, repository adapter hoặc API V1
- Đổi quy tắc format khi đang chuyển lời gọi

Điều kiện dừng:
- Không còn consumer hợp lệ của relay
- Không tạo dependency ngược hay message chain mới
~~~

Mẫu này hữu ích vì ghi **bằng chứng và trách nhiệm**, chứ không chỉ một nhận xét “thừa một class”. Nếu thiếu thông tin consumer ngoài, hãy ghi rõ chưa đủ điều kiện xóa.

## 14. Những bẫy thường gặp khi “dọn” lớp trung gian

### Bẫy A — Đếm forwarding ratio rồi xóa mọi class trên 80%

Tỷ lệ chỉ giúp chọn nơi review. Một facade có 90% forwarding nhưng là public SDK ổn định có thể đáng giữ hơn một lớp có 40% forwarding nhưng mọi logic khác cũng vô nghĩa.

### Bẫy B — Đổi tên thay vì đổi trách nhiệm

`UserManager` thành `UserDelegate` hoặc `UserProxy` mà body vẫn chỉ forward không tự giải quyết vấn đề. Cần làm rõ giá trị riêng của tầng hoặc loại bỏ nó khi an toàn.

### Bẫy C — Đẩy HTTP/SQL/SDK thẳng vào domain

Một adapter mỏng có thể bảo vệ ranh giới dependency và schema. Xóa nó có thể khiến entity biết status HTTP, query SQL hoặc SDK của nhà cung cấp.

### Bẫy D — Bỏ authorization vì nó chỉ một dòng

`await auth.assertCanView(...)` có thể là **điều kiện bảo mật quan trọng nhất** trong method. Nếu bỏ lớp, phải giữ cùng kiểm tra ở boundary khác được thiết kế và test, không cho request bypass.

### Bẫy E — Bỏ các hook/decorator mà không biết framework đang làm gì

Annotation cho transaction, retry, caching hoặc tracing có thể được thực thi ở runtime. Đọc body một dòng không đủ để khẳng định class không có chức năng.

### Bẫy F — Bỏ factory rồi tạo singleton sai scope

Một factory có thể chọn connection/transaction theo request. Nếu không hiểu lifecycle, refactor có thể làm dữ liệu tenant này chảy sang tenant khác.

### Bẫy G — Đổi exception trong lúc inline

Nếu lớp trung gian đang catch/normalize error, bỏ nó có thể đổi kiểu, mã lỗi hoặc leak thông tin. Cần test nhánh lỗi và bảo vệ hợp đồng trước khi chuyển.

### Bẫy H — Nhầm compatibility adapter với lớp thừa

Đôi khi người dùng ngoài vẫn gọi method cũ. Một adapter mỏng dùng trong giai đoạn migration có **giá trị hiện tại**, dù sau đó có thể bỏ. Hãy có kế hoạch version và consumer migration.

### Bẫy I — Bỏ wrapper rồi nhân bản logic ở các caller

Thay `relay.csv(rows)` bằng việc mỗi caller tự format CSV có thể tạo **Duplicate Code**. Hãy cho caller gọi **chính formatter chung**; không copy implementation.

### Bẫy J — Tạo message chain dài hơn

Nếu caller phải gọi `order.getCustomer().getMembership().getPoints()` thay vì một API đúng trách nhiệm, việc xóa một method forward có thể tăng coupling. Cân nhắc Hide Delegate hoặc phương thức miền có tên.

### Bẫy K — Xem lớp mỏng là lỗi dù nó có chính sách quan trọng

Một lớp `BillingCommandHandler` có vài dòng nhưng đảm nhiệm quyền, transaction và idempotency có thể là nơi lý tưởng để điều phối. **Độ ngắn** và **số lượng class** không phải chất lượng thiết kế.

### Bẫy L — Xóa layer nhưng không cập nhật consumer/config

Không chỉ import trong source mà cả DI binding, plugin registration, serializable type, reflection, route mapping và test fixtures có thể tham chiếu class. Chỉ xóa file trước sẽ gây lỗi runtime khó tìm.

## 15. Bài tập thực hành: nhận diện hay giữ lại?

Với từng tình huống, trả lời **(1)** tầng đó chuyển tiếp những gì, **(2)** có giá trị ranh giới nào, **(3)** hành động phù hợp, **(4)** test gì để chứng minh?

### Tình huống A — Relay thuần cho formatter

`ReportRelay` có `csv()`, `summary()`, `title()` và mỗi method gọi một method tương ứng của `ReportFormatter`. Chỉ một màn hình nội bộ dùng relay; không có config/DI đặc biệt.

**Gợi ý:** Ứng viên Middle Man rõ. Có thể cho màn hình dùng formatter trực tiếp, bỏ relay và registration thừa. Test payload, error propagation và khởi tạo.

### Tình huống B — Port thanh toán có một implementation

`PaymentGateway` là interface được use case dùng; adapter duy nhất tích hợp SDK nhà cung cấp. Một phương thức adapter chỉ gọi `sdk.charge()` sau khi map request.

**Gợi ý:** Đây có thể là **dependency boundary** thực. Một implementation không chứng minh Middle Man. Giữ port/adapter nếu nó tách miền khỏi SDK, chuẩn hóa kết quả/lỗi hoặc cho phép test; kiểm tra contract của charge và idempotency.

### Tình huống C — Controller gọi service kiểm tra quyền

`InvoiceController` gọi `AuthorizedInvoiceReader.findById(user,id)`. Reader kiểm tra quyền rồi mới gọi repository. Đề xuất cho controller gọi repository trực tiếp.

**Gợi ý:** Không được bỏ kiểm tra quyền. Đây không phải thuần forwarding. Nếu muốn đơn giản hóa, phải thiết kế lại boundary và test cross-tenant/unauthorized trước; không dùng quy tắc “lớp mỏng phải xóa”.

### Tình huống D — Facade công khai của thư viện

`LegacyCustomerFacade.getName(id)` chỉ gọi `CustomerDirectory.getName(id)`, nhưng có ba plugin bên ngoài đang dùng public API này.

**Gợi ý:** Facade có **giá trị compatibility**. Có thể giữ làm adapter V1, đánh dấu deprecation và chuyển consumer theo lộ trình. Xóa ngay là breaking change.

### Tình huống E — Hai wrapper trong đường gọi

`OrderController` → `OrderManager` → `OrderProxy` → `OrderService`; manager và proxy chỉ forward, không có public contract. Service mới thực hiện authorization và transaction.

**Gợi ý:** Cân nhắc bỏ manager/proxy, **giữ service bảo vệ use case**. Test authorization, lỗi, transaction và DI wiring; không đẩy repository trực tiếp vào controller.

### Tình huống F — Logger Decorator

`TracingPaymentGateway` đo thời gian, ghi trace có correlation ID rồi gọi `PaymentGateway.charge()`. Phần lớn method còn lại forward.

**Gợi ý:** Decorator có trách nhiệm tracing có thể đáng giữ. Kiểm tra policy về dữ liệu nhạy cảm, propagation, error/finally và scope; không kết luận từ tỷ lệ forwarding.

### Tình huống G — Wrapper chỉ thay tên method cho domain

`ShippingQuoteProxy.cost(weight)` gọi `TariffCalculator.fee(weight)`, nhưng proxy là tên đã công bố cho plugin cũ. Nội bộ mới đang dùng calculator.

**Gợi ý:** Có thể chuyển caller nội bộ sang calculator; giữ proxy như compatibility adapter cho plugin. Chỉ bỏ sau migration đã được xác minh.

### Tình huống H — Delegation để che graph khách hàng

`Customer.shippingCity()` gọi `customer.address.city()` để không cho màn hình biết quan hệ địa chỉ bên trong. Method được dùng rộng và domain owner đã cam kết API này.

**Gợi ý:** Có thể là **Hide Delegate có giá trị**, không phải Middle Man thừa chỉ vì một dòng. Xác định `shippingCity` có nghĩa đúng trong miền hay cần một recipient snapshot; kiểm tra thay đổi cấu trúc Address không ảnh hưởng consumer.

### Tình huống I — Factory luôn tạo một object nhưng giữ transaction scope

`UnitOfWorkFactory.forRequest()` trả Unit of Work theo request, rồi các service dùng nó để commit/rollback. Đề xuất thay bằng một Unit of Work singleton.

**Gợi ý:** Có lifecycle cần thiết; không đổi thành singleton tùy tiện. Test transaction isolation giữa hai request, rollback, retry và đóng resource.

### Tình huống J — Lớp có ba method forward và một method có policy

`ReportAccessService` có ba method chuyển thẳng formatter, nhưng `download(user,reportId)` kiểm tra quyền rồi stream file.

**Gợi ý:** Không xóa cả class. Có thể bỏ ba method forward không cần thiết, giữ method download/authorization theo boundary. Test không có đường bypass và public contract nếu có.

### Tình huống K — Một wrapper chọn tenant từ global mutable state

`TenantOrderProxy.get(id)` lấy `currentTenantId` từ singleton rồi gọi repository. Controller định gọi repository trực tiếp để giảm layer.

**Gợi ý:** Proxy có rủi ro riêng về **Global Data/tenant bleed**. Không chỉ bỏ proxy rồi quên tenant. Thiết kế tenant context từ nguồn đã xác thực, truyền tường minh hoặc scope đúng, kiểm tra quyền ở repository và test interleaving hai tenant.

### Tình huống L — Dùng facade một câu lệnh nhưng đổi lỗi

`BillingFacade.charge()` gọi gateway và chuyển exception của vendor thành `PaymentDeclined` theo contract public. Phần còn lại chỉ là forwarding.

**Gợi ý:** Error mapping là **hành vi có giá trị**. Nếu bỏ facade, phải giữ cùng error semantics tại adapter/port thích hợp. Cần test success, decline, timeout và không lộ message nhạy cảm.

## 16. Quy trình review có căn cứ

Khi đọc một class đáng nghi, bạn có thể dùng mẫu:

~~~text
Tên lớp / đường gọi:
- RevenueReportRelay, nội bộ presentation module
- MonthlyReportScreen -> Relay -> Formatter

Dấu hiệu:
- 3/3 method là forwarding cùng tham số
- Không biến đổi kết quả, lỗi, policy hoặc side effect
- Constructor chỉ giữ RevenueReportFormatter

Ranh giới cần kiểm chứng:
- Relay có nằm trong public SDK hoặc plugin API không?
- Có DI scope, decorator, interceptors hoặc dynamic consumers không?
- Direct dependency vào formatter có phù hợp cùng layer không?

Nếu tất cả đều không:
- Remove Middle Man
- Screen trực tiếp gọi Formatter
- Bỏ relay và wiring không còn dùng

Behavior phải giữ:
- CSV header/day/amount và thứ tự dòng
- Summary rowCount/totalVnd, empty input
- Title và error propagation
- Không thêm IO, cache, retry hoặc auth ngoài ý muốn

Điều kiện thành công:
- Test/contract pass ở phạm vi liên quan
- Không tạo Message Chains, Feature Envy hoặc coupling hạ tầng
- Người sửa CSV chỉ cần tìm logic tại Formatter
~~~

Đối với hệ thống lớn, sổ ghi trên nên kèm **danh sách consumer công khai và dependency registration đã xác minh**; nếu chưa có thông tin, ghi nhận đó là blocker trước khi xóa class. Kết luận “Middle Man” từ việc đọc vài dòng source chưa đủ để thay đổi kiến trúc có tác động rộng.

## 17. Checklist cuối bài

- [ ] Tôi đã phân biệt **forwarding thật** với **delegation mang giá trị thiết kế** chưa?
- [ ] Đã xác định đúng **caller, delegate, nơi hành vi thực hiện và đường tạo object** chưa?
- [ ] Class có phần lớn method chỉ chuyển tham số/kết quả và không thêm quyết định không?
- [ ] Có **authorization, transaction, retry, cache, logging/audit, error mapping hoặc validation** ẩn trong class, decorator hay DI không?
- [ ] Nó có phải **public Facade, Adapter, port hoặc compatibility layer** được consumer dùng không?
- [ ] Nếu bỏ lớp, caller có phải hiểu SQL, SDK vendor, cấu trúc object graph hoặc chi tiết internal không?
- [ ] Đã kiểm tra **dynamic imports, plugin, reflection, DI registration và resource lifecycle** chưa?
- [ ] Có bằng chứng về **chi phí điều hướng hoặc nhiều điểm sửa** khi thay chữ ký không?
- [ ] Quyết định có dựa vào **trách nhiệm và hợp đồng**, không phải forwarding ratio cố định không?
- [ ] Có thể chỉ bỏ một số phương thức forwarding mà vẫn giữ policy/boundary có giá trị không?
- [ ] Sau refactor, có tránh **Message Chains, Feature Envy, Large Class và Duplicate Code** mới không?
- [ ] Có test kết quả, trường hợp rỗng, lỗi, thứ tự hoặc số lần gọi ở mức hợp đồng cần thiết không?
- [ ] API/JSON/DB và những public consumer còn hoạt động như đã cam kết không?
- [ ] Scope dependency có giữ đúng request, tenant và transaction không?
- [ ] Lớp được loại có **không còn consumer hợp lệ**, và wiring/test doubles đã được chuyển đầy đủ chưa?
- [ ] Code sau refactor có giúp người mới **tìm đúng nơi có hành vi** nhanh hơn không?

**Điều cần nhớ:** **Middle Man** không phải lời kết tội dành cho mọi lớp mỏng hoặc mọi lời gọi ủy quyền. Nó là dấu hiệu một tầng **chỉ chuyển tiếp mà không còn giá trị riêng**, làm đường gọi và việc bảo trì dài ra. Hãy xác định **một tầng bảo vệ điều gì** trước khi xóa: public contract, quyền truy cập, transaction, schema, dependency boundary hay chỉ một bước trung gian thừa. Nếu không có giá trị thực, **Remove Middle Man** giúp đưa caller đến đúng đối tượng chịu trách nhiệm; nếu có ranh giới cần bảo vệ, **giữ hoặc chỉ đơn giản hóa phần forwarding dư**. Một quyết định refactoring tốt giảm chi phí đọc hiểu mà không đánh đổi tính đúng, bảo mật và khả năng tương thích.
