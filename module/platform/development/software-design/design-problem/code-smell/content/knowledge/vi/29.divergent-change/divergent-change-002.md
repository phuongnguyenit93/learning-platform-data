# Phân tích lịch sử sửa mã theo nghiệp vụ, lưu trữ, giao tiếp và trình bày

> **Chương:** Nhiều lý do thay đổi  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — học nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; rèn cách kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn kỹ thuật refactoring phù hợp thay vì sửa máy móc.

Một class có thể vẫn ngắn, có tên hợp lý và có unit test, nhưng mỗi lần thay đổi một yêu cầu khác nhau lại phải sửa đúng class đó. Hôm nay thay công thức thuế, ngày mai đổi cách lưu database, tuần sau thêm field vào JSON API, rồi đổi định dạng biên nhận theo ngôn ngữ. Nếu các lý do này **không cùng một trách nhiệm**, class có thể đang mắc code smell **Divergent Change** (nhiều lý do thay đổi).

Divergent Change thường biểu hiện như sau: **một class bị kéo vào nhiều loại thay đổi độc lập**, vì nó đang gom những trách nhiệm có owner, người yêu cầu hoặc nhịp thay đổi khác nhau. Rủi ro không chỉ là class dài; đó là mỗi thay đổi có thể vô tình ảnh hưởng một khu vực khác, khiến review, test và dự đoán tác động trở nên khó khăn.

Có thể dùng **lịch sử Git** để phát hiện mẫu này. Ta xem một class đã thay đổi trong những commit nào, đọc diff và phân loại **lý do nghiệp vụ đứng sau từng lần sửa**: chính sách miền, lưu trữ, giao tiếp API, trình bày, vận hành hay tích hợp. Nếu một class thường xuyên bị sửa bởi nhiều nhóm lý do độc lập, đó là bằng chứng để điều tra trách nhiệm.

Nhưng **nhiều commit chạm cùng một file chưa đủ kết luận Divergent Change**. Một application service có thể thay đổi vì workflow thực sự đổi; một file adapter có thể cần đổi khi hợp đồng bên ngoài thay; một class điều phối nhỏ có thể cố ý phản ánh một use case. Cần phân biệt **nhiều lý do thay đổi một class** với **một lý do thay đổi nhiều class** (Shotgun Surgery), rồi xác định ranh giới đúng theo ngữ nghĩa và hợp đồng.

Bài học này trình bày cách đọc history có mục đích, lập ma trận lý do thay đổi, kiểm chứng bằng caller và test, sau đó tách trách nhiệm bằng các kỹ thuật như **Extract Class, Move Method, Extract Function, Introduce Parameter Object** hoặc giữ nguyên phần điều phối có ý nghĩa. Mục tiêu là làm cho mỗi thành phần có **một nhóm lý do thay đổi liên quan**, không phải tạo một class cho mỗi method.

Sau bài học, bạn có thể:

- Phân biệt Divergent Change với Shotgun Surgery, Large Class, Long Method và các thay đổi xuyên tầng hợp lệ.
- Dùng `git log`, `git show`, `git blame`, `git log -S/-G` và lịch sử PR để tìm những lần sửa cùng class.
- Phân loại commit theo **lý do thay đổi**: nghiệp vụ, persistence, API/integration, presentation và vận hành.
- Lập ma trận **class × reason-to-change** từ các diff thực tế thay vì chỉ đếm số file.
- Nhận diện nhiễu do formatter, rename, generated code, migration và commit gộp nhiều mục tiêu.
- Xác định owner và ranh giới phù hợp trước khi tách class.
- Refactor ví dụ TypeScript từ một service nhiều trách nhiệm thành policy, repository, mapper, formatter và application service điều phối.
- Viết test độc lập cho hành vi nghiệp vụ, hợp đồng lưu trữ, API và trình bày trước/sau thay đổi.
- Đánh giá kết quả bằng lịch sử, coupling, số lý do thay đổi và tác động tới caller, không chỉ số dòng hoặc số class.

## 1. Divergent Change là gì?

Divergent Change là tình huống **một module/class thường xuyên phải sửa vì nhiều nguyên nhân không liên quan trực tiếp với nhau**. Một class có thể có nhiều method, nhưng điều đáng chú ý là mỗi nhóm method phục vụ một lý do thay đổi riêng.

Ví dụ, `InvoiceService`:

- Sửa khi kế toán thay đổi quy tắc tính thuế.
- Sửa khi nhóm dữ liệu thay đổi schema database.
- Sửa khi nhóm API đổi tên hoặc cấu trúc JSON response.
- Sửa khi sản phẩm đổi cách trình bày biên nhận theo locale.

Nếu những thay đổi ấy đều đòi hỏi chỉnh cùng một class, nó có thể đang chứa nhiều trách nhiệm. Mỗi thay đổi có phạm vi kiểm thử và rủi ro riêng, nhưng lại cùng đi qua một điểm sửa.

### 1.1. Phân biệt “nhiều lý do” với “nhiều bước”

Một method điều phối có thể gọi nhiều bước nhưng vẫn có một lý do thay đổi: **workflow của use case**. Ngược lại, một class chỉ có bốn method đơn giản vẫn có thể bị Divergent Change nếu mỗi method đổi theo một nhóm yêu cầu khác nhau.

| Câu hỏi | Có thể là dấu hiệu Divergent Change? |
| --- | --- |
| Một class bị sửa khi chính sách thuế thay đổi và cũng bị sửa khi JSON API đổi? | Có, nếu hai thay đổi có owner và contract độc lập |
| Một application service có load → validate → save → publish trong một workflow? | Chưa chắc; đó có thể là một trách nhiệm điều phối |
| Một class chứa cả tính phí, đọc DB, serialize JSON và render HTML? | Ứng viên mạnh vì các lý do thay đổi khác nhau |
| Một class được sửa nhiều lần chỉ vì cùng một chính sách nghiệp vụ phát triển? | Không nhất thiết; cùng một lý do có thể tạo nhiều commit |
| Một file thay đổi do rename/format ở toàn module? | Không đủ bằng chứng |
| Một class thay đổi vì một use case mới đòi hỏi phối hợp nhiều bước thuộc cùng nghiệp vụ? | Có thể hợp lý; cần xem trách nhiệm có độc lập không |

### 1.2. Phân biệt với Shotgun Surgery

Hai smell có hướng nhìn khác nhau:

- **Divergent Change:** một nơi phải thay đổi vì nhiều lý do.
- **Shotgun Surgery:** một lý do thay đổi buộc phải sửa nhiều nơi.

Ví dụ:

| Tình huống | Smell có thể gặp |
| --- | --- |
| `InvoiceService` bị sửa riêng cho thuế, database, JSON API và format biên nhận | Divergent Change |
| Đổi một quy tắc thuế phải sửa cùng công thức ở InvoiceService, OrderService và ExportWorker | Shotgun Surgery, có thể kèm Duplicate Code |
| Một class thuế duy nhất chứa nhiều loại thuế, render, lưu DB và gửi email | Divergent Change/Large Class |
| Một policy thuế được dùng đúng ở nhiều caller, caller chỉ điều phối | Không tự động là smell |
| Một use case orchestration thay đổi khi thứ tự workflow thay đổi | Có thể là trách nhiệm hợp lệ |

Hai smell có thể tồn tại đồng thời. Một class quá nhiều trách nhiệm có thể vừa bị sửa vì nhiều lý do, vừa chứa một công thức bị sao chép ra nhiều nơi. **Phải phân tích từng quyết định và từng điểm chứa logic**, không chỉ gắn một nhãn cho file.

## 2. Xác định các nhóm lý do thay đổi

Trước khi mở Git, hãy định nghĩa các nhóm lý do có thể liên quan tới ca đang điều tra. Không cần dùng cùng một taxonomy cho mọi hệ thống; điều quan trọng là **nhóm phản ánh contract và owner thực tế**.

| Nhóm lý do | Ví dụ thay đổi | Owner thường gặp |
| --- | --- | --- |
| **Nghiệp vụ (domain/business)** | Thuế suất, cách làm tròn, điều kiện miễn thuế, hạn thanh toán | Domain policy/entity |
| **Lưu trữ (persistence)** | Tên cột, index, ORM mapping, transaction, schema | Repository/mapper/migration |
| **Giao tiếp (API/integration)** | JSON field, HTTP status, event schema, đối tác | Controller/DTO/adapter |
| **Trình bày (presentation)** | Locale, nhãn, HTML, format tiền/ngày | Presenter/formatter/UI |
| **Vận hành (operations)** | Logging, metrics, retry, timeout, circuit breaker | Adapter/infra/observability |
| **Bảo mật (security)** | Authorization, masking, tenant boundary, audit | Security/application boundary |
| **Điều phối use case** | Thứ tự các bước nghiệp vụ, transaction boundary | Application service |

Một class không cần có đúng một method hoặc một file cho mỗi hàng. Ta cần xem **nhóm lý do nào độc lập**. Ví dụ, API DTO và mapper có thể cùng thuộc một contract giao tiếp; tách chúng thành nhiều class chỉ vì tên khác nhau không tự động cải thiện thiết kế.

### 2.1. Câu hỏi “ai yêu cầu thay đổi này?”

Đối với từng commit, ghi lại:

- Yêu cầu đến từ **nghiệp vụ**, nhóm nền tảng, API consumer, thiết kế sản phẩm hay vận hành?
- Điều gì buộc code phải thay đổi?
- Nếu chỉ nhóm yêu cầu đó đổi, các phần khác có cần thay theo không?
- Class đang chứa quyết định hay chỉ chuyển đổi dữ liệu theo hợp đồng?
- Có lý do hợp lệ khiến hai trách nhiệm phải thay cùng nhau không?

Nguồn yêu cầu giúp tìm **reason-to-change**, nhưng không nên dùng tên team để kết luận ownership. Một team có thể sở hữu nhiều contract; một contract có thể có nhiều người bảo trì.

## 3. Ca nghiên cứu: InvoiceService thay đổi theo bốn hướng độc lập

Giả sử ứng dụng bán hàng cần lập hóa đơn. Một class `InvoiceService` đang:

1. Tính thuế theo vùng và mức thuế.
2. Lưu hóa đơn bằng một database adapter cụ thể.
3. Tạo JSON response cho API.
4. Tạo chuỗi biên nhận theo locale.

Các hành vi cùng xuất hiện trong một use case nhưng **không cùng lý do thay đổi**. Chính sách thuế có thể đổi mà schema DB không đổi; API có thể đổi field mà cách tính thuế không đổi; ngôn ngữ hiển thị có thể thêm mà cả hai phần kia giữ nguyên.

### 3.1. Giả định nghiệp vụ của ví dụ

Để test có kết quả cụ thể, ví dụ sử dụng quy tắc minh họa:

- Mỗi dòng hóa đơn có số tiền trước thuế tính bằng **cents**.
- Thuế suất được truyền vào dưới dạng basis points; `1.000 bps = 10%`.
- Thuế của mỗi hóa đơn được làm tròn tới cent gần nhất bằng `Math.round(taxableSubtotalCents * rateBps / 10_000)`.
- Hóa đơn trong ví dụ chỉ có một nhóm thuế; không xử lý nhiều mức thuế, giảm trừ hoặc compound tax.
- Tổng tiền = subtotal + tax.
- Persistence lưu một snapshot hóa đơn đã tính.
- API response và biên nhận là hai contract trình bày khác nhau.
- Locale trong ví dụ chỉ hỗ trợ `en` và `vi`; format biên nhận không được làm thay đổi giá trị tiền đã lưu.

Đây là **chính sách giả định phục vụ bài học**, không phải hướng dẫn kế toán hay quy định thuế tại một quốc gia cụ thể. Trong hệ thống thật, cách tính và làm tròn thuế phải theo hợp đồng nghiệp vụ/pháp lý đã xác nhận.

### 3.2. Các kiểu dữ liệu ban đầu

```ts
type InvoiceLine = Readonly<{
  sku: string;
  unitPriceCents: number;
  quantity: number;
}>;

type InvoiceDraft = Readonly<{
  id: string;
  customerId: string;
  lines: ReadonlyArray<InvoiceLine>;
}>;

type TaxContext = Readonly<{
  rateBps: number;
}>;

type InvoiceSnapshot = Readonly<{
  id: string;
  customerId: string;
  subtotalCents: number;
  taxCents: number;
  totalCents: number;
}>;

type InvoiceApiResponse = Readonly<{
  invoiceId: string;
  customer: string;
  subtotal: number;
  tax: number;
  total: number;
}>;

type Locale = "en" | "vi";
```

Các kiểu này tách **dữ liệu đầu vào**, **snapshot miền đã tính**, và **response API**. Dùng cùng một kiểu cho tất cả tầng thường khiến schema bên ngoài và mô hình nội bộ dính chặt vào nhau.

## 4. Trước refactoring: một class có nhiều lý do thay đổi

### 4.1. InvoiceService cũ

```ts
interface InvoiceDatabase {
  insert(record: InvoiceSnapshot): Promise<void>;
}

class InvoiceServiceBefore {
  constructor(private readonly db: InvoiceDatabase) {}

  async createAndSave(
    draft: InvoiceDraft,
    taxContext: TaxContext
  ): Promise<InvoiceSnapshot> {
    // Lý do thay đổi 1: chính sách nghiệp vụ tính thuế.
    const subtotalCents = calculateSubtotalCents(draft.lines);

    if (!Number.isSafeInteger(taxContext.rateBps)
        || taxContext.rateBps < 0) {
      throw new Error("Invalid tax rate");
    }

    const taxNumerator = subtotalCents * taxContext.rateBps;
    if (!Number.isSafeInteger(taxNumerator)) {
      throw new Error("Invalid invoice amount");
    }
    const taxCents = Math.round(taxNumerator / 10_000);
    const totalCents = subtotalCents + taxCents;

    if (!Number.isSafeInteger(taxCents)
        || !Number.isSafeInteger(totalCents)) {
      throw new Error("Invalid invoice amount");
    }

    const snapshot: InvoiceSnapshot = {
      id: draft.id,
      customerId: draft.customerId,
      subtotalCents,
      taxCents,
      totalCents
    };

    // Lý do thay đổi 2: chi tiết lưu trữ.
    await this.db.insert(snapshot);
    return snapshot;
  }

  // Lý do thay đổi 3: contract JSON API.
  toApiResponse(snapshot: InvoiceSnapshot): InvoiceApiResponse {
    return {
      invoiceId: snapshot.id,
      customer: snapshot.customerId,
      subtotal: snapshot.subtotalCents,
      tax: snapshot.taxCents,
      total: snapshot.totalCents
    };
  }

  // Lý do thay đổi 4: ngôn ngữ và trình bày.
  formatReceipt(
    snapshot: InvoiceSnapshot,
    locale: Locale
  ): string {
    if (locale === "vi") {
      return "Hóa đơn " + snapshot.id
        + ": Tổng " + snapshot.totalCents + " cents";
    }
    return "Invoice " + snapshot.id
      + ": Total " + snapshot.totalCents + " cents";
  }
}
```

Một class duy nhất chịu trách nhiệm về công thức thuế, validation dòng hàng, database insert, JSON field mapping và ngôn ngữ biên nhận. Mỗi phần có thể thay đổi độc lập. Đặc biệt, method `createAndSave` trộn **tính toán thuần** với **I/O**.

### 4.2. Những thay đổi lịch sử giả định

Giả sử lịch sử minh họa có các commit sau. **Hash, ngày và file là dữ liệu dựng để thực hành**, không phải kết quả đã truy vấn từ một repository thật.

| Commit minh họa | Lý do trong yêu cầu | Phần của `InvoiceService` bị sửa |
| --- | --- | --- |
| `a10b4e1` | Kế toán đổi cách làm tròn thuế | Đoạn tính `taxCents` |
| `b22c8d0` | Database chuyển tên/kiểu cột | Đoạn tạo record và `db.insert` |
| `c37a9f2` | API đổi `customer` thành `customerId` và tiền thành minor-unit fields | `toApiResponse` |
| `d41e6b3` | Sản phẩm thêm ngôn ngữ tiếng Việt | `formatReceipt` |
| `e8a6f11` | Thêm quy tắc miễn thuế cho nhóm hàng | Đoạn tính thuế |
| `f902d33` | Thêm audit metadata khi ghi hóa đơn | Đoạn persistence |

Một cách đọc sai là: “InvoiceService thay đổi sáu lần, vậy class quá lớn”. Cách đọc tốt hơn là: **có ít nhất bốn nhóm lý do độc lập**, và hai trong số đó có thể lại thuộc cùng một nhóm nghiệp vụ hoặc lưu trữ.

### 4.3. Ma trận class × reason-to-change

| Class | Nghiệp vụ thuế | Lưu trữ | API | Trình bày |
| --- | :---: | :---: | :---: | :---: |
| `InvoiceServiceBefore` | ✓ | ✓ | ✓ | ✓ |
| Tax policy riêng |  |  |  |  |
| Repository riêng |  |  |  |  |
| API mapper riêng |  |  |  |  |
| Receipt formatter riêng |  |  |  |  |

Bảng này không phải sơ đồ class mong muốn; nó thể hiện **một class đang bị nhiều nhóm yêu cầu kéo vào**. Ta sẽ phân tách theo lý do, nhưng giữ một application service để điều phối use case tạo hóa đơn.

### 4.4. Cùng một class đổi vì nhiều lý do không có nghĩa mỗi method đều phải thành class

Một hàm nhỏ `toApiResponse` có thể ở một module mapper; một formatter thuần có thể chỉ là một hàm. Chỉ tách thành class khi có lợi ích về **owner, contract, dependency, testability hoặc lifecycle**. Tránh tạo `TaxCalculatorFactoryProvider` chỉ để bọc một phép nhân.

## 5. Đọc lịch sử Git để xác nhận Divergent Change

Phần này hướng dẫn một quy trình có thể áp dụng cho repository thực. Những đường dẫn và commit bên dưới đều là ví dụ.

### 5.1. Xem lịch sử của class nghi vấn

```bash
# Lịch sử của một file, theo ngày và thông điệp commit.
git log --follow --date=short \
  --pretty=format:'%h %ad %s' -- src/billing/invoice-service.ts

# Thống kê các file đổi trong một commit.
git show --stat --oneline a10b4e1

# Đọc diff chi tiết của commit.
git show --format=fuller a10b4e1 -- src/billing/invoice-service.ts
```

Dùng `--follow` khi file từng được rename để Git cố theo dõi lịch sử một file. Nó **không bảo đảm** tìm thấy mọi lần code được tách/di chuyển sang file khác; sau khi Extract Class, cần lần theo tên method, biểu thức hoặc commit refactor.

### 5.2. Tìm thay đổi theo đoạn code

```bash
# Tìm commit làm thay đổi số lần xuất hiện một chuỗi.
git log -S 'rateBps' -- src/billing/

# Tìm diff có dòng thêm/xóa khớp regex.
git log -G 'taxCents|roundingMode' -- src/billing/

# Lần theo dòng hiện tại và commit gần nhất tác động.
git blame -L 30,65 -- src/billing/invoice-service.ts
```

- `-S` (pickaxe) hữu ích khi một literal/identifier được thêm hoặc bỏ; nó có thể bỏ sót trường hợp đổi cách viết nhưng số lần xuất hiện không đổi.
- `-G` tìm dòng diff khớp regex; regex phải đủ rộng để bắt biến thể nhưng đủ hẹp để tránh nhiễu.
- `git blame` giúp truy về commit gần nhất tác động các dòng hiện tại; nó không chứng minh ai tạo ra quyết định hay vì sao quyết định đúng.

Nếu công thức chuyển từ `rateBps` sang `taxPolicy.calculate(...)`, search literal sẽ không đủ. Hãy đọc commit Extract Class, tìm lịch sử method cũ và caller mới. **History cần được nối qua rename/move, không chỉ search tên hiện tại.**

### 5.3. Phân loại từng commit bằng ngữ cảnh

Với mỗi commit nghi vấn, ghi:

| Trường | Câu hỏi |
| --- | --- |
| Hash/PR/ticket | Thay đổi nào và yêu cầu nào? |
| Hunk | Dòng/method nào thực sự đổi? |
| Reason | Nghiệp vụ, lưu trữ, API, trình bày hay vận hành? |
| Owner | Ai sở hữu contract bị thay đổi? |
| Caller | Những nơi nào phụ thuộc vào phần này? |
| Tests | Test nào đổi, và chúng đang bảo vệ contract nào? |
| Co-change | File nào đổi cùng, vì lý do gì? |
| Nhiễu | Formatter, rename, generated code, migration hoặc cleanup? |
| Bằng chứng ngược | Có lý do hợp lệ khiến trách nhiệm phải nằm cùng class không? |

Không phân loại chỉ theo **commit message**. Một commit “update invoice” có thể chứa nhiều thay đổi; một commit “refactor billing” có thể chỉ đổi cấu trúc không thay hành vi. Đọc diff và ticket/PR khi có thể.

### 5.4. Dùng Git theo thời gian để tránh chọn mẫu tùy ý

```bash
# Lấy các commit trong một giai đoạn đủ dài để thấy mẫu.
git log --since="2025-01-01" --until="2026-12-01" \
  --date=short --pretty=format:'%h %ad %s' \
  -- src/billing/invoice-service.ts

# So sánh các mốc/tag nếu dự án có release tags.
git diff v2.3.0..v2.4.0 -- src/billing/invoice-service.ts
```

Khoảng thời gian phải phù hợp vòng đời sản phẩm. Nếu module mới có một tháng lịch sử, đừng so với module đã tồn tại năm năm. Nếu lịch sử bị squash, shallow clone hoặc repository được tách, hãy ghi giới hạn. **Không bịa ra xu hướng** từ một commit duy nhất.

## 6. Phân biệt các mẫu lịch sử có thể gây hiểu nhầm

### 6.1. Divergent Change: một class, nhiều lý do

Ví dụ `InvoiceService` bị sửa vì thuế, persistence, API và trình bày. Các thay đổi có thể diễn ra ở những commit riêng, thậm chí do những nhóm khác nhau yêu cầu.

### 6.2. Shotgun Surgery: một lý do, nhiều class

Đổi thuế suất mà phải sửa `InvoiceService`, `OrderService` và `ExportWorker` vì mỗi class tự tính thuế. Đây là hướng ngược lại: **một quyết định bị phân tán ra nhiều owner**.

### 6.3. Một application service điều phối nhiều collaborator

Một use case `CreateInvoice` có thể gọi TaxPolicy, Repository và Publisher. Nó có nhiều dependency nhưng vẫn có một lý do thay đổi: **workflow tạo hóa đơn**. Nếu thay đổi thứ tự save/publish hoặc thêm bước phê duyệt, service điều phối phải thay đổi; đó không tự động là Divergent Change.

### 6.4. Nhiều tầng cùng thay đổi theo một contract

Đổi API response field có thể cần sửa mapper, controller test, OpenAPI schema và client types. Đây là một **thay đổi giao tiếp xuyên tầng** có chủ đích. Không tách mỗi phần khỏi nhau tới mức không thể đồng bộ contract.

### 6.5. Một class thay đổi vì nhiều yêu cầu nhưng cùng một trách nhiệm

Một `TaxPolicy` có thể thay đổi nhiều lần vì nhiều quy tắc thuế khác nhau. Nếu các quy tắc đều thuộc **cùng một chính sách thuế** và có cùng owner, số commit lớn chưa đủ để nói class có nhiều trách nhiệm. Cần phân biệt **nhiều biến thể của một lý do** với **nhiều lý do độc lập**.

### 6.6. File đổi nhiều do cơ học

Formatter, đổi tên, chuyển thư mục, generated code, import sort, migration và cleanup có thể tạo co-change lớn. Lọc chúng trước khi phân loại. Đặc biệt, một commit format toàn bộ module không nên được tính như một lý do nghiệp vụ.

## 7. Sau refactoring: mỗi nhóm lý do có owner phù hợp

Ta tách phần nghiệp vụ thuế, lưu trữ, API và trình bày. Application service vẫn điều phối. Dưới đây là code minh họa sau refactoring; trong code thực tế chỉ duy trì **một implementation có thẩm quyền** của mỗi trách nhiệm.

### 7.1. Tách phép tính thuế thành policy

```ts
interface TaxPolicy {
  calculateTaxCents(
    subtotalCents: number,
    context: TaxContext
  ): number;
}

class StandardTaxPolicy implements TaxPolicy {
  calculateTaxCents(
    subtotalCents: number,
    context: TaxContext
  ): number {
    if (!Number.isSafeInteger(subtotalCents)
        || subtotalCents < 0) {
      throw new Error("Invalid invoice amount");
    }
    if (!Number.isSafeInteger(context.rateBps)
        || context.rateBps < 0) {
      throw new Error("Invalid tax rate");
    }

    const taxNumerator = subtotalCents * context.rateBps;
    if (!Number.isSafeInteger(taxNumerator)) {
      throw new Error("Invalid invoice amount");
    }
    const taxCents = Math.round(taxNumerator / 10_000);

    if (!Number.isSafeInteger(taxCents)) {
      throw new Error("Invalid invoice amount");
    }
    return taxCents;
  }
}
```

Policy sở hữu **cách tính thuế và hợp đồng rounding**. Ví dụ chỉ có một tax rate cho toàn hóa đơn. Nếu sản phẩm có nhiều nhóm hàng, miễn thuế, thuế compound hoặc policy theo ngày hiệu lực, cần mở rộng contract có chủ đích và test từng trường hợp. Không thêm cờ tùy tiện để phục vụ mọi luật thuế vào một method khổng lồ.

### 7.2. Tách subtotal và validation dòng hàng

```ts
function calculateSubtotalCents(
  lines: ReadonlyArray<InvoiceLine>
): number {
  let subtotal = 0;

  for (const line of lines) {
    if (!line.sku.trim()
        || !Number.isSafeInteger(line.unitPriceCents)
        || line.unitPriceCents < 0
        || !Number.isSafeInteger(line.quantity)
        || line.quantity <= 0) {
      throw new Error("Invalid invoice line");
    }

    const lineTotal = line.unitPriceCents * line.quantity;
    if (!Number.isSafeInteger(lineTotal)) {
      throw new Error("Invalid invoice amount");
    }

    subtotal += lineTotal;
    if (!Number.isSafeInteger(subtotal)) {
      throw new Error("Invalid invoice amount");
    }
  }

  return subtotal;
}
```

Phần subtotal không nhất thiết cần class. Hàm thuần là lựa chọn phù hợp khi không có state hoặc collaborator riêng.

### 7.3. Repository sở hữu lưu trữ

```ts
interface InvoiceRepository {
  save(snapshot: InvoiceSnapshot): Promise<void>;
}

interface InvoiceDatabase {
  insert(record: Readonly<{
    invoice_id: string;
    customer_id: string;
    subtotal_minor: number;
    tax_minor: number;
    total_minor: number;
  }>): Promise<void>;
}

class SqlInvoiceRepository implements InvoiceRepository {
  constructor(private readonly db: InvoiceDatabase) {}

  async save(snapshot: InvoiceSnapshot): Promise<void> {
    await this.db.insert({
      invoice_id: snapshot.id,
      customer_id: snapshot.customerId,
      subtotal_minor: snapshot.subtotalCents,
      tax_minor: snapshot.taxCents,
      total_minor: snapshot.totalCents
    });
  }
}
```

Repository chịu trách nhiệm mapping từ snapshot nội bộ sang schema lưu trữ. Nếu tên cột hoặc ORM đổi, `SqlInvoiceRepository` và migration là nơi cần xem xét. **Không đưa tên cột SQL vào TaxPolicy hoặc ReceiptFormatter.**

Trong ví dụ, interface database là abstraction minh họa; adapter thực tế cần xử lý transaction, unique constraint, retry, optimistic locking và mapping lỗi theo contract của storage.

### 7.4. API mapper sở hữu contract JSON

```ts
function toInvoiceApiResponse(
  snapshot: InvoiceSnapshot
): InvoiceApiResponse {
  return {
    invoiceId: snapshot.id,
    customer: snapshot.customerId,
    subtotal: snapshot.subtotalCents,
    tax: snapshot.taxCents,
    total: snapshot.totalCents
  };
}
```

Nếu API cần đổi `customer` thành `customerId`, mapper/DTO và contract API là nơi cần thay. Không để domain snapshot bị đổi tên field nội bộ chỉ vì public JSON schema thay đổi.

### 7.5. Formatter sở hữu ngôn ngữ và cách hiển thị

```ts
function formatInvoiceReceipt(
  snapshot: InvoiceSnapshot,
  locale: Locale
): string {
  if (locale === "vi") {
    return "Hóa đơn " + snapshot.id
      + ": Tổng " + snapshot.totalCents + " cents";
  }
  if (locale === "en") {
    return "Invoice " + snapshot.id
      + ": Total " + snapshot.totalCents + " cents";
  }
  throw new Error("Unsupported locale");
}
```

Trong ví dụ `Locale` là union, nhánh cuối khó xảy ra ở code TypeScript được type-check, nhưng có thể gặp dữ liệu runtime không hợp lệ. Ở boundary thực, parse/validate locale trước khi gọi formatter. Format hiển thị không được sửa snapshot tiền.

### 7.6. Application service giữ trách nhiệm điều phối

```ts
class CreateInvoiceServiceAfter {
  constructor(
    private readonly taxPolicy: TaxPolicy,
    private readonly repository: InvoiceRepository
  ) {}

  async createAndSave(
    draft: InvoiceDraft,
    taxContext: TaxContext
  ): Promise<InvoiceSnapshot> {
    const subtotalCents = calculateSubtotalCents(draft.lines);
    const taxCents = this.taxPolicy.calculateTaxCents(
      subtotalCents,
      taxContext
    );

    const totalCents = subtotalCents + taxCents;
    if (!Number.isSafeInteger(totalCents)) {
      throw new Error("Invalid invoice amount");
    }

    const snapshot: InvoiceSnapshot = {
      id: draft.id,
      customerId: draft.customerId,
      subtotalCents,
      taxCents,
      totalCents
    };

    await this.repository.save(snapshot);
    return snapshot;
  }
}
```

Application service còn một method orchestration, nhưng nó **không còn sở hữu** chi tiết rounding, schema SQL, JSON field hay ngôn ngữ hiển thị. Nó điều phối một use case: tính subtotal → áp policy thuế → tạo snapshot → lưu. Nếu thay workflow này, service có lý do hợp lệ để thay đổi.

Không cần thêm một class riêng chỉ để gọi `toInvoiceApiResponse` hoặc `formatInvoiceReceipt` nếu các hàm thuần đủ rõ. Tách theo **lý do thay đổi và ranh giới contract**, không theo số lượng method.

## 8. Ma trận trách nhiệm sau refactoring

| Thành phần | Lý do thay đổi chính | Có thể thay đổi độc lập khi |
| --- | --- | --- |
| `StandardTaxPolicy` | Chính sách thuế và rounding | Thuế suất/cách tính thay đổi |
| `calculateSubtotalCents` | Quy tắc xác thực/tính subtotal | Hợp đồng dòng hóa đơn thay đổi |
| `SqlInvoiceRepository` | Schema, ORM, storage | Database hoặc mapping đổi |
| `toInvoiceApiResponse` | Public API schema | Consumer/API version đổi |
| `formatInvoiceReceipt` | Locale/copywriting/format | Ngôn ngữ hoặc cách hiển thị đổi |
| `CreateInvoiceServiceAfter` | Workflow tạo và lưu hóa đơn | Thứ tự use case/transaction orchestration đổi |
| `InvoiceSnapshot` | Contract nội bộ đã tính | Mô hình hóa đơn miền đổi |

Một ma trận tốt **không đòi mỗi thành phần chỉ đổi vì đúng một từ khóa**. Chính sách thuế có thể đổi vì luật mới, hợp đồng khách hàng hoặc quy tắc làm tròn; đó vẫn có thể là **cùng trách nhiệm thuế**. Persistence có thể đổi do schema, index hoặc transaction; chúng thuộc trách nhiệm lưu trữ, dù có nhiều yêu cầu khác nhau.

## 9. Kiểm chứng bằng test trước và sau

Một refactoring chỉ có giá trị khi các contract được giữ và những lý do thay đổi có owner rõ hơn. Test phải **độc lập với implementation**, không chỉ gọi cả hai phiên bản rồi so chúng với nhau.

### 9.1. Fixture và expected cụ thể

```ts
import { describe, expect, it } from "vitest";

const draft: InvoiceDraft = {
  id: "INV-100",
  customerId: "CUS-20",
  lines: [
    { sku: "A", unitPriceCents: 1000, quantity: 2 },
    { sku: "B", unitPriceCents: 500, quantity: 1 }
  ]
};

const taxContext: TaxContext = {
  rateBps: 1000
};

const expectedSnapshot: InvoiceSnapshot = {
  id: "INV-100",
  customerId: "CUS-20",
  subtotalCents: 2500,
  taxCents: 250,
  totalCents: 2750
};
```

Ví dụ subtotal `2 × 1000 + 1 × 500 = 2500`, tax `2500 × 10% = 250`, total `2750` cents. Các số này là expected độc lập cho fixture.

### 9.2. Test policy thuế và mốc làm tròn

```ts
describe("StandardTaxPolicy", () => {
  const policy = new StandardTaxPolicy();

  it("tính 10% trên 2500 cents", () => {
    expect(policy.calculateTaxCents(2500, taxContext)).toBe(250);
  });

  it("làm tròn tới cent theo hợp đồng", () => {
    expect(policy.calculateTaxCents(1005, taxContext)).toBe(101);
  });

  it("từ chối rate âm hoặc không phải số nguyên an toàn", () => {
    expect(() => policy.calculateTaxCents(1000, {
      rateBps: -1
    })).toThrow("Invalid tax rate");

    expect(() => policy.calculateTaxCents(1000, {
      rateBps: Number.NaN
    })).toThrow("Invalid tax rate");
  });

  it("từ chối subtotal không hợp lệ", () => {
    expect(() => policy.calculateTaxCents(-1, taxContext))
      .toThrow("Invalid invoice amount");
  });
});
```

Test `1005 cents × 10% = 100.5 cents` theo `Math.round` cho kết quả 101. Với quy tắc tài chính thực, phải xác nhận cách làm tròn và xử lý dấu âm theo currency/contract; không mặc định mọi hệ thống đều dùng quy tắc JavaScript này.

### 9.3. Test tổng hóa đơn trước/sau

```ts
describe("invoice creation contract", () => {
  it("giữ snapshot đã tính", async () => {
    const beforeDb: InvoiceSnapshot[] = [];
    const afterDb: InvoiceSnapshot[] = [];

    const before = new InvoiceServiceBefore({
      async insert(record) {
        beforeDb.push({ ...record });
      }
    });

    const after = new CreateInvoiceServiceAfter(
      new StandardTaxPolicy(),
      {
        async save(record) {
          afterDb.push({ ...record });
        }
      }
    );

    await expect(before.createAndSave(draft, taxContext))
      .resolves.toEqual(expectedSnapshot);

    await expect(after.createAndSave(draft, taxContext))
      .resolves.toEqual(expectedSnapshot);

    expect(beforeDb).toEqual([expectedSnapshot]);
    expect(afterDb).toEqual([expectedSnapshot]);
  });

  it("từ chối dòng hàng quantity không hợp lệ trước khi lưu", async () => {
    const saved: InvoiceSnapshot[] = [];
    const after = new CreateInvoiceServiceAfter(
      new StandardTaxPolicy(),
      { async save(record) { saved.push(record); } }
    );

    const invalidDraft: InvoiceDraft = {
      ...draft,
      lines: [{ sku: "A", unitPriceCents: 100, quantity: 0 }]
    };

    await expect(after.createAndSave(invalidDraft, taxContext))
      .rejects.toThrow("Invalid invoice line");

    expect(saved).toEqual([]);
  });
});
```

Test này dùng fake persistence lưu snapshot. Nó bảo vệ **dữ liệu và thứ tự không lưu khi validation lỗi**, nhưng không mô phỏng transaction DB thật, unique constraint hay rollback. Những hợp đồng đó cần integration test ở adapter.

### 9.4. Test API mapper và format độc lập

```ts
describe("invoice output contracts", () => {
  it("giữ JSON API shape cũ", () => {
    expect(toInvoiceApiResponse(expectedSnapshot)).toEqual({
      invoiceId: "INV-100",
      customer: "CUS-20",
      subtotal: 2500,
      tax: 250,
      total: 2750
    });
  });

  it("format biên nhận theo locale mà không đổi snapshot", () => {
    expect(formatInvoiceReceipt(expectedSnapshot, "vi"))
      .toBe("Hóa đơn INV-100: Tổng 2750 cents");

    expect(formatInvoiceReceipt(expectedSnapshot, "en"))
      .toBe("Invoice INV-100: Total 2750 cents");

    expect(expectedSnapshot.totalCents).toBe(2750);
  });

  it("từ chối locale không hỗ trợ ở runtime", () => {
    expect(() => formatInvoiceReceipt(
      expectedSnapshot,
      "fr" as Locale
    )).toThrow("Unsupported locale");
  });
});
```

API mapper và formatter có test riêng. Nếu gom chúng vào một test lớn của service, thay đổi locale có thể làm test persistence fail dù không có contract nào liên quan.

### 9.5. Test lỗi persistence và trình tự điều phối

```ts
it("không trả thành công khi repository save thất bại", async () => {
  const trace: string[] = [];

  const service = new CreateInvoiceServiceAfter(
    new StandardTaxPolicy(),
    {
      async save() {
        trace.push("save");
        throw new Error("Storage unavailable");
      }
    }
  );

  await expect(service.createAndSave(draft, taxContext))
    .rejects.toThrow("Storage unavailable");

  expect(trace).toEqual(["save"]);
});
```

Test này xác nhận lỗi lưu được truyền tiếp. Nếu application service còn publish event sau save, phải test **save → commit → publish** theo contract thật; không giả định một Promise `save` là transaction atomic.

### 9.6. Kiểm thử lý do thay đổi bằng boundary, không phải số file

Sau refactor, có thể dùng các nhóm test riêng:

- **Tax tests:** thay rounding/threshold chỉ tác động policy và contract tax.
- **Repository tests:** thay cột/schema chỉ tác động mapper/repository và integration persistence.
- **API contract tests:** thay response field chỉ tác động DTO/mapper/client contract.
- **Presentation tests:** thêm locale chỉ tác động formatter/copywriting.
- **Use case tests:** thay workflow mới ảnh hưởng orchestration và các side effect liên quan.

Không cần test rằng “khi thay thuế, API mapper không bị sửa” bằng một quy tắc Git. Thay vào đó, **độc lập hóa contract và dependency**, rồi review diff tương lai xem các lớp có bị kéo vào không cần thiết hay không.

## 10. Dùng lịch sử để kiểm chứng sau refactoring

Lịch sử trước và sau có thể so sánh **theo nhóm lý do**, nhưng không nên chỉ đếm file.

Ví dụ minh họa:

| Thay đổi tương lai | Trước | Sau |
| --- | --- | --- |
| Đổi rounding thuế | `InvoiceServiceBefore` | `StandardTaxPolicy` + test tax |
| Đổi tên cột DB | `InvoiceServiceBefore` | `SqlInvoiceRepository` + migration |
| Đổi JSON response | `InvoiceServiceBefore` | API mapper/DTO + contract test |
| Thêm locale | `InvoiceServiceBefore` | `formatInvoiceReceipt` + presentation test |
| Đổi workflow tạo hóa đơn | `InvoiceServiceBefore` | `CreateInvoiceServiceAfter` và orchestration tests |

Nếu mỗi thay đổi sau vẫn phải sửa application service chỉ vì nó chứa tất cả code, refactor chưa tách đủ. Nhưng nếu application service phải thay khi **thứ tự use case thực sự thay đổi**, đó là hợp lý.

### 10.1. Một ghi nhận tốt trong PR

> “InvoiceService trước đây chứa bốn nhóm lý do thay đổi: tax calculation, persistence mapping, API response và receipt formatting. Tách tax policy, repository adapter, API mapper và formatter; application service giữ orchestration. Test độc lập bảo vệ snapshot, rounding, JSON shape và locale.”

### 10.2. Một ghi nhận chưa đủ

> “InvoiceService từ 180 dòng giảm còn 60 dòng; đã giải quyết Divergent Change.”

Số dòng giảm không chứng minh owner đúng. Có thể chỉ chuyển code sang bốn file mới nhưng tất cả vẫn phụ thuộc lẫn nhau, hoặc một class mới có tên khác nhưng vẫn có nhiều lý do thay đổi.

## 11. Khi nào không nên tách class?

### 11.1. Một class có nhiều method nhưng cùng một lý do thay đổi

Một `TaxPolicy` có thể có `calculateStandardTax`, `calculateReducedTax` và `isExempt`. Nếu tất cả là một policy có cùng owner và cần thay đổi cùng nhau, tách từng method thành một class có thể gây **over-fragmentation**.

### 11.2. Application service điều phối một use case

Một `CreateInvoiceService` load input, tính toán qua policy, lưu snapshot và trả kết quả. Nó có nhiều dependency nhưng vẫn có một trách nhiệm: **điều phối use case tạo hóa đơn**. Không tách thành một service cho mỗi dòng gọi.

### 11.3. Một adapter bảo vệ contract bên ngoài

Một `InvoiceApiAdapter` có thể mapping request, response và error format vì tất cả cùng thuộc một **giao tiếp API**. Nếu chúng cùng một contract và một nhịp versioning, gom trong adapter có thể hợp lý.

### 11.4. Một formatter nhỏ có thể là hàm thuần

Nếu formatter chỉ có hai nhánh locale và không cần lifecycle/config riêng, function trong module presentation là đủ. Không cần tạo interface và dependency injection chỉ để áp dụng pattern.

### 11.5. Chưa có bằng chứng lịch sử

Nếu class mới tạo, chỉ có một commit và không có yêu cầu tương lai rõ, không cần tách chỉ vì có thể sẽ có nhiều thay đổi. Ghi nhận giả thuyết và đợi bằng chứng từ caller, test hoặc nhu cầu thực tế.

## 12. Các bẫy khi dùng Git history

### 12.1. Nhầm commit lớn với nhiều lý do

Một commit đổi nhiều phần có thể vì một migration xuyên tầng. Hãy phân tích **hunk và mục đích**; không coi mỗi file là một trách nhiệm độc lập.

### 12.2. Chỉ nhìn commit message

Thông điệp “update invoice” quá chung. Đọc diff, PR/ticket và test để hiểu lý do. Nếu thiếu context, ghi rõ độ tin cậy thay vì suy đoán.

### 12.3. Dùng `git blame` để quy trách nhiệm cá nhân

`blame` truy vết commit gần nhất tác động dòng; không cho biết ai chịu trách nhiệm nghiệp vụ hoặc ai gây ra bug. Nó có thể chỉ ghi nhận format, rename hoặc code movement. Dùng để lần theo bối cảnh, không để quy lỗi cá nhân.

### 12.4. Không theo dõi code movement

Sau Extract Class, tên method có thể biến mất khỏi file cũ. Search tên hiện tại không tìm thấy lịch sử ban đầu. Đọc commit refactor, dùng `git log --follow` khi phù hợp và lần theo biểu thức/ý nghĩa.

### 12.5. Đếm số nhóm thay đổi theo từ khóa

“tax”, “db”, “api” trong commit message có thể không phản ánh nội dung thực. Một commit “fix invoice” có thể đổi rounding; một commit “tax update” có thể chỉ đổi UI copy. Phân loại bằng **diff và contract**, không chỉ bằng từ khóa.

### 12.6. Bỏ qua generated code và migration

Generated client, schema migration và snapshot test có thể thay đổi cùng code nguồn theo quy trình đúng. Tìm **nguồn định nghĩa có thẩm quyền**; không tách chúng ra theo cách làm mất khả năng tái tạo.

### 12.7. Coi số commit là số lý do

Một thay đổi nghiệp vụ có thể trải qua 10 commit; 10 commit không có nghĩa 10 trách nhiệm. Ngược lại, một commit gộp nhiều yêu cầu có thể che nhiều lý do. Phân loại theo **ý định**, không theo số lượng.

### 12.8. Gộp các contract khác nhau vì chúng cùng nằm trong một class

Một class hiện có thể làm adapter cho hai phiên bản API vì compatibility yêu cầu. Tách chúng có thể đúng nếu versioning độc lập, nhưng không được phá contract consumer. Phải xem scope và thời gian hỗ trợ.

### 12.9. Tạo một class “God Policy” mới

Tách bốn trách nhiệm khỏi `InvoiceService` rồi đưa tất cả vào `InvoicePolicyManager` không giải quyết gốc. Chọn owner cụ thể và giữ orchestration riêng; tránh một lớp mới có cùng bốn lý do thay đổi.

### 12.10. Tách quá sâu làm tăng coupling

Một class cho mỗi getter hoặc một interface cho mỗi phép cộng có thể khiến thay đổi đơn giản phải đi qua quá nhiều file. Tách khi có **lý do thay đổi độc lập hoặc contract/lifecycle riêng**, không chỉ để làm class nhỏ.

## 13. Chỉ số và bằng chứng hỗ trợ đánh giá

| Tín hiệu | Có thể cho biết | Giới hạn |
| --- | --- | --- |
| Số nhóm lý do độc lập chạm một class | Ứng viên Divergent Change | Phải đọc diff, không phân loại bằng tên commit |
| Số commit theo từng nhóm | Tần suất thay đổi | Một yêu cầu có thể tạo nhiều commit |
| Tỷ lệ hunk thuộc mỗi trách nhiệm | Mức trộn logic trong class | Không phản ánh hết lý do thay đổi |
| Số dependency không liên quan tới một use case | Coupling giữa trách nhiệm | Dependency có thể là ranh giới điều phối hợp lệ |
| Số test cần dựng DB khi chỉ test rounding | Testability và dependency lẫn lộn | Fake DB có thể che bug persistence |
| Số caller phụ thuộc implementation nội bộ | Mức rò rỉ cấu trúc | API công khai có thể chủ ý ổn định |
| Số file cần sửa cho một lý do cụ thể | Có thể là Shotgun Surgery | Test/schema/UI cùng đổi có thể hợp lệ |
| Số class bị sửa vì nhiều lý do khác nhau | Phạm vi phân tán trách nhiệm | Có thể do commit gộp hoặc history nhiễu |
| Thời gian review theo loại thay đổi | Khả năng cô lập trách nhiệm | Bị ảnh hưởng bởi quy mô PR và kinh nghiệm |
| Regression do thay đổi không liên quan | Bằng chứng rủi ro coupling | Không có bug báo cáo không chứng minh thiết kế tốt |

### 13.1. Ma trận lý do thay đổi có trọng số?

Một team có thể gán mức tin cậy cho từng lần sửa:

| Điểm | Diễn giải |
| --- | --- |
| **3 — rõ** | Diff và ticket cho thấy một contract/owner độc lập |
| **2 — có khả năng** | Diff gợi ý một nhóm lý do nhưng thiếu ticket/context |
| **1 — mơ hồ** | Commit lớn, formatter hoặc nhiều mục tiêu trộn lẫn |
| **0 — không tính** | Generated, rename thuần hoặc thay đổi không liên quan |

Điểm số chỉ giúp **ưu tiên nơi cần review**, không phải thước đo khoa học về chất lượng thiết kế. Nếu dữ liệu lịch sử không đầy đủ, cần nói rõ thay vì tạo độ chính xác giả.

### 13.2. Đánh giá sau refactor

Một kết quả tốt có thể là:

- Thuế đổi không còn đòi hỏi chỉnh mapper DB hoặc formatter.
- Schema DB đổi không ảnh hưởng TaxPolicy.
- Locale mới không buộc thay InvoiceSnapshot.
- API response đổi không sửa công thức tính tiền.
- Workflow vẫn được kiểm thử ở application service.
- Không có duplicated policy mới ở caller.

Một kết quả kém có thể là:

- Mỗi trách nhiệm có một class mới nhưng tất cả cùng import `InvoiceService`.
- TaxPolicy cần database, locale và HTTP request để tính thuế.
- Formatter sửa snapshot để thay cách hiển thị.
- Repository quyết định mức thuế theo tên cột.
- Application service bị tách thành nhiều lớp chỉ forwarding, khiến caller phải điều hướng qua nhiều tầng.

## 14. Workflow điều tra và refactor

```mermaid
flowchart TD
    A["Chọn class có lịch sử thay đổi dày"] --> B["Thu thập commit, PR và diff"]
    B --> C["Phân loại lý do từng hunk"]
    C --> D["Lập ma trận class x reason-to-change"]
    D --> E{"Có nhiều lý do độc lập?"}
    E -- "Chưa rõ" --> F["Xem caller, contract, test và owner"]
    F --> D
    E -- "Không" --> G["Giữ class hoặc chỉ làm sạch phần cần thiết"]
    E -- "Có" --> H["Xác định trách nhiệm và ranh giới mới"]
    H --> I["Viết characterization/contract tests"]
    I --> J["Extract policy, repository, mapper, formatter"]
    J --> K["Giữ application orchestration"]
    K --> L["Test hành vi, API, persistence và presentation"]
    L --> M{"Coupling giảm và contract được giữ?"}
    M -- "Không" --> N["Xem lại ranh giới hoặc rollback bước nhỏ"]
    N --> H
    M -- "Có" --> O["Chuyển caller, so sánh lịch sử sau refactor"]
```

### Bước 1 — Chọn class từ dấu hiệu, không chọn theo độ dài

Có thể bắt đầu với class bị sửa nhiều, class có nhiều dependency hoặc class thường xuất hiện trong các bug liên quan tới nhiều khu vực. Đây là **cách khoanh vùng**, không phải tiêu chí kết luận.

### Bước 2 — Thu thập một giai đoạn lịch sử đủ đại diện

Lấy commit/PR liên quan qua nhiều release hoặc một chu kỳ sản phẩm. Ghi giới hạn của dữ liệu: squash, shallow clone, chuyển repository, generated code, hoặc lịch sử thiếu ticket.

### Bước 3 — Đọc từng diff và tách reason-to-change

Một commit có thể có nhiều lý do; một lý do có thể trải qua nhiều commit. Gắn nhãn theo **contract thực sự bị đổi**, không theo một file hoặc một nhóm người.

### Bước 4 — Lập ma trận class × reason

Đánh dấu class nào đang chứa logic của nghiệp vụ, persistence, API, presentation và operations. Sau đó ghi **bằng chứng** cho từng dấu ✓: method/hunk, caller, test và yêu cầu.

### Bước 5 — Tìm ranh giới theo owner

Hỏi ai sở hữu quy tắc, ai sở hữu schema, ai sở hữu public API và ai sở hữu copywriting. Đừng tách nếu hai phần cần thay đổi cùng nhau theo cùng một contract.

### Bước 6 — Khóa hợp đồng bằng test

Ghi expected độc lập cho số tiền, rounding, lỗi, JSON shape, locale và thứ tự lưu. Nếu phát hiện bug cũ, tách sửa bug với refactoring hoặc đánh dấu rõ phạm vi thay đổi hành vi.

### Bước 7 — Tách từng trách nhiệm nhỏ

Có thể Extract Class cho policy/repository; Extract Function cho phép tính thuần; Move Method về owner; tạo mapper/formatter ở boundary. Chỉ làm một bước có thể review, chạy test rồi tiếp tục.

### Bước 8 — Giữ use case orchestration nếu nó có lý do tồn tại

Không xóa application service chỉ vì nó còn nhiều lời gọi. Nó có thể sở hữu workflow, transaction boundary, authorization, idempotency và event timing. Nếu service vẫn chứa chi tiết schema/locale/tax sau khi tách, tiếp tục đánh giá.

### Bước 9 — So sánh các kịch bản thay đổi giả định

Thử các yêu cầu:

- Thuế suất đổi: cần sửa thành phần nào?
- Database đổi schema: cần sửa thành phần nào?
- API đổi response field: cần sửa thành phần nào?
- Thêm locale: cần sửa thành phần nào?
- Workflow tạo hóa đơn đổi thứ tự: cần sửa thành phần nào?

Nếu mỗi yêu cầu chỉ chạm nhóm trách nhiệm liên quan và contract xuyên tầng được cập nhật đúng, ranh giới có thể đã rõ hơn.

### Bước 10 — Ghi lại lý do và quyết định giữ lại

Nêu rõ những gì đã tách, những gì vẫn được giữ chung và vì sao. Một class orchestration có thể tiếp tục thay đổi khi workflow đổi; đó là **trách nhiệm được chủ động giữ**, không phải thất bại của refactoring.

## 15. Bài tập vận dụng

### Bài tập A — Phân loại lịch sử

`InvoiceService` bị sửa trong các commit đổi VAT, đổi tên cột DB, thêm locale và sửa JSON response. Bạn có thể kết luận gì, và cần thêm bằng chứng gì?

*Gợi ý:* Đây là ứng viên Divergent Change với bốn nhóm lý do. Đọc diff, test, caller, ticket/PR và xác nhận các contract có owner độc lập trước khi tách.

### Bài tập B — Một class đổi 20 lần vì cùng policy

`TaxPolicy` có 20 commit vì thay đổi thuế suất, rounding, exemption và effective date. Có chắc đây là Divergent Change?

*Gợi ý:* Không. Các thay đổi có thể cùng thuộc trách nhiệm tax policy. Cần phân biệt nhiều biến thể của một lý do với các lý do độc lập như DB/API/presentation.

### Bài tập C — Một PR sửa sáu tầng

PR thêm field `taxBreakdown` vào response, lưu dữ liệu chi tiết và hiển thị trên UI. Đây là Divergent Change hay Shotgun Surgery?

*Gợi ý:* Không thể kết luận từ số file. Đây có thể là một thay đổi contract xuyên tầng hợp lệ. Kiểm tra nơi nào đang tự quyết định cùng một quy tắc, nơi nào chỉ map/lưu/trình bày.

### Bài tập D — Chuyển logic thuế vào repository

Một developer muốn đưa `calculateTaxCents` vào repository vì repository đang đọc tax rate từ DB. Điều gì cần xem xét?

*Gợi ý:* Đọc tax rate từ storage là trách nhiệm repository/config adapter; tính thuế theo policy là trách nhiệm nghiệp vụ. Có thể use case tải context rồi gọi policy. Không để schema DB quyết định vị trí của domain rule.

### Bài tập E — API mapper và domain model

Public API đổi field `customer` thành `customerId`. Có nên đổi tên field trong `InvoiceSnapshot` để “đồng bộ” không?

*Gợi ý:* Không tự động. Snapshot nội bộ và public response là hai contract khác nhau. Mapper là nơi chuyển đổi; chỉ đổi domain nếu ngữ nghĩa nội bộ thực sự đổi.

### Bài tập F — Formatter và dữ liệu tiền

Một formatter đổi `2750 cents` thành chuỗi tiền tệ địa phương bằng cách sửa `snapshot.totalCents` trước khi trả về. Rủi ro là gì?

*Gợi ý:* Trình bày đang mutate dữ liệu miền và có thể làm thay đổi kết quả persistence/caller sau. Formatter nên trả representation mới, không thay snapshot.

### Bài tập G — Application service vẫn có nhiều dependency

Sau refactor, `CreateInvoiceService` nhận TaxPolicy và Repository. Có phải nó vẫn Divergent Change vì biết hai collaborator?

*Gợi ý:* Không nhất thiết. Nó có thể sở hữu một workflow tạo hóa đơn. Nếu nó tiếp tục tự xử lý rounding, SQL mapping và locale thì mới cần xem lại.

### Bài tập H — History bị squash

Repository chỉ còn một commit chứa toàn bộ lịch sử phát triển. Có thể dùng Git để chứng minh class từng đổi vì bốn lý do không?

*Gợi ý:* Không đủ lịch sử. Ghi rõ giới hạn; dùng code hiện tại, tests, PR/ticket lưu bên ngoài nếu có và caller để tạo giả thuyết. Không tự dựng commit.

### Bài tập I — Một class có method thuộc hai nhóm

`InvoiceService` chứa `calculateTax` và `calculateTotal`. Hai method đều thay đổi khi chính sách thuế đổi. Có nên tách `calculateTotal` không?

*Gợi ý:* Cần xem total có chỉ là invariant tính tổng sau tax, có owner nghiệp vụ riêng hay không. Cùng một thay đổi có thể là một trách nhiệm thuế/tổng tiền liên quan. Không tách theo tên method.

### Bài tập J — Refactor tạo quá nhiều class

Một PR biến từng method của InvoiceService thành một class với interface riêng. Code mới có nhiều dependency injection và lớp chỉ forwarding. Cần đánh giá gì?

*Gợi ý:* Có thể đã over-fragment. Gom những phần cùng contract/lifecycle, dùng hàm thuần cho logic nhỏ và chỉ tạo abstraction khi có lý do thay đổi độc lập.

### Bài tập K — Đổi persistence có kéo theo policy không?

Database đổi từ integer cents sang decimal amount. TaxPolicy vẫn làm việc trên minor units. Những thay đổi nào có thể hợp lệ?

*Gợi ý:* Repository/mapper chuyển representation; có thể cần test precision/rounding ở adapter. Không để TaxPolicy phụ thuộc tên cột, nhưng cũng không giả định conversion không thể ảnh hưởng contract tiền.

### Bài tập L — Lịch sử cho thấy UI và API luôn cùng sửa

Có phải UI và API phải cùng một class vì thường xuất hiện cùng commit?

*Gợi ý:* Không. Chúng có thể cùng phản ánh một public contract nhưng có nhịp versioning và lý do thay đổi khác nhau. Xem boundary, consumer và cách mapping; co-change không chứng minh chung owner.

### Phiếu phân tích lịch sử và trách nhiệm

```text
Class nghi vấn:           InvoiceService
Khoảng history:           Các release đủ đại diện; ghi rõ giới hạn
Commit/PR:                Hash + ticket + diff, không chỉ commit message
Lý do nghiệp vụ:          Tax rate, rounding, exemption
Lý do lưu trữ:            DB schema, mapping, transaction
Lý do giao tiếp:          API response, event contract
Lý do trình bày:          Locale, copywriting, receipt format
Hunk/caller:               Method và các consumer liên quan
Nhiễu đã lọc:             Formatter, rename, generated, migration cơ học
Bằng chứng ngược:         Có contract nào cần các phần thay đổi cùng nhau?
Owner sau refactor:       TaxPolicy / Repository / API Mapper / Formatter
Phần orchestration giữ:   CreateInvoiceService
Hợp đồng cần giữ:         Snapshot, rounding, lỗi, JSON, locale, I/O
Test:                     Policy, mapper, formatter, repository, use case
Chỉ số:                   Reason-to-change, caller, coupling, regression
Giới hạn:                 History thiếu/squash, ticket không truy cập được
Tiêu chí thành công:      Mỗi thay đổi chạm đúng nhóm trách nhiệm
```

## Ghi nhớ

**Dùng lịch sử sửa mã để xác định một class đang bị nhiều lý do độc lập kéo vào.** Đọc commit và diff ở cấp method, phân loại theo **nghiệp vụ, lưu trữ, giao tiếp và trình bày**, đối chiếu caller, test và owner. Đừng kết luận chỉ từ số commit hoặc số file; một application service điều phối nhiều bước hay một thay đổi xuyên tầng có thể hoàn toàn hợp lệ. Khi bằng chứng cho thấy trách nhiệm độc lập đang trộn, hãy tách bằng **Extract Class, Move Method, hàm thuần hoặc mapper/formatter** phù hợp, đồng thời giữ workflow ở application service. Kiểm chứng **kết quả, lỗi, rounding, API shape, persistence và side effects** bằng test độc lập trước/sau. Thành công là **mỗi thành phần có nhóm lý do thay đổi rõ hơn, các contract được giữ và một yêu cầu không vô tình làm hỏng trách nhiệm khác** — không phải tạo càng nhiều class càng tốt.
