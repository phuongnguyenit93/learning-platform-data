# Đánh giá tác động tới API công khai và các lớp con hiện có

**Inappropriate Inheritance** (kế thừa không phù hợp) là code smell xuất hiện khi một lớp kế thừa từ lớp khác chủ yếu để tận dụng vài phương thức hoặc đoạn cài đặt, trong khi quan hệ **“là một loại của”** (*is-a*) và hợp đồng thay thế không thật sự đúng. Lớp con có thể vô tình làm lộ những thao tác nó không nên hỗ trợ, phải override để ném lỗi, phụ thuộc vào chi tiết `protected`, hoặc bị ảnh hưởng bởi thay đổi nhỏ ở lớp cha.

Một hướng refactoring phổ biến là **Replace Inheritance with Delegation**: thay quan hệ `extends` bằng một thành phần được sở hữu và ủy quyền có chủ đích. Nhưng khi lớp đã là **API công khai**, có những lớp con trong ứng dụng khác, hoặc được framework nhận diện qua kế thừa, việc bỏ `extends` không chỉ là sửa vài dòng code. Những bên dùng **phương thức được kế thừa, `super`, hook `protected`, constructor, `instanceof`, generic bound** hoặc metadata có thể bị ảnh hưởng.

Trong chương **Kế thừa không phù hợp** của học phần Code Smell, bài học này tập trung vào câu hỏi: **sau khi thay quan hệ kế thừa, ta đã bảo vệ được những hợp đồng công khai và điểm mở rộng đang có chưa?** Giống Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, mùi mã là tín hiệu cần đối chiếu ngữ cảnh, test và chi phí bảo trì; không nên xóa kế thừa theo công thức “composition luôn tốt hơn inheritance”.

Sau bài học, bạn có thể:

- Lập danh mục **API công khai**, API `protected` và các giả định runtime mà lớp con/caller đang sử dụng.
- Phân biệt **tái sử dụng cài đặt** với **hợp đồng subtype** và nhận diện các vi phạm Liskov Substitution Principle (LSP).
- Dự đoán tác động của việc bỏ `extends` đối với import, constructor, method override, `super`, kiểm tra kiểu và các consumer ngoài module.
- Thiết kế một lõi dùng **composition**, đồng thời giữ **compatibility adapter** tạm thời khi có lớp con cũ cần hỗ trợ.
- Viết characterization/contract tests cho đường gọi của lớp cha, lớp con hiện có, đường lỗi và khả năng thay thế.
- Lập kế hoạch migration, deprecation hoặc phiên bản breaking change dựa trên bằng chứng thay vì suy đoán.

## 1. Kế thừa không phù hợp: vấn đề không nằm ở từ khóa `extends`

Hãy xem một lớp xuất bản báo cáo cần ghi nội dung lên storage. Vì muốn tái sử dụng `upload`, lập trình viên cho nó kế thừa `StorageClient`:

```ts
class StorageClient {
  upload(key: string, contents: string): void { /* ghi dữ liệu */ }
  remove(key: string): void { /* xóa dữ liệu */ }
  exists(key: string): boolean { return false; }
}

class ReportPublisher extends StorageClient {
  publish(report: Report): string {
    const key = "reports/" + report.id + ".txt";
    this.upload(key, report.contents);
    return key;
  }
}
```

Về nghĩa nghiệp vụ, **ReportPublisher là đối tượng xuất bản báo cáo, không phải một StorageClient tổng quát**. Tuy nhiên, theo kiểu kế thừa, mọi nơi có `ReportPublisher` cũng có thể gọi `remove`, `exists` hoặc dùng nó ở nơi chấp nhận `StorageClient`. API công khai của lớp con bị mở rộng ngoài chủ ý.

Điều này đáng nghi vì:

1. **Hợp đồng sai vai trò:** một người dùng báo cáo có thể xóa bất kỳ key nào qua `publisher.remove(...)` dù nghiệp vụ chỉ yêu cầu xuất bản.
2. **Phụ thuộc vào base class:** thay chữ ký hoặc cơ chế ghi của `StorageClient` có thể làm `ReportPublisher` và các subclass bị ảnh hưởng, kể cả khi chức năng báo cáo không đổi.
3. **Tái sử dụng sai hướng:** `ReportPublisher` cần **một khả năng lưu**, không nhất thiết cần *trở thành* mọi khả năng của storage client.
4. **Khó thu hẹp API:** xóa `extends` có thể làm caller và subclass cũ mất những phương thức hoặc điểm mở rộng đang sử dụng.

Tuy nhiên, nếu trong một hệ thống khác “publisher” thật sự là **một storage service chuyên biệt** với đầy đủ hợp đồng của storage, kế thừa vẫn có thể hợp lý. Cần xem hành vi, người sử dụng, invariant và khả năng thay thế; tên lớp hoặc sơ đồ UML tự nó chưa chứng minh mùi mã.

### Những câu hỏi đầu tiên khi nhìn thấy hierarchy

| Câu hỏi | Bằng chứng cần tìm | Nguy cơ nếu bỏ qua |
| --- | --- | --- |
| Lớp con có thật sự hỗ trợ mọi hành vi của lớp cha? | Hợp đồng, pre/postconditions, test dùng qua kiểu base | Vi phạm LSP, subclass ném `UNSUPPORTED` |
| Quan hệ kế thừa có chỉ nhằm dùng 1–2 helper? | Method được gọi, lý do thay đổi | Inherited API không đúng trách nhiệm |
| Lớp con đã là public API chưa? | Export, package, SDK, downstream consumers | Xóa `extends` thành breaking change |
| Có subclass ngoài package không? | Plugin, extension points, docs, Git history | Mất override hook và cách gọi `super` |
| `protected` hoặc state của base có được dùng không? | `protected` fields, override, dynamic dispatch | Cần thiết kế lại extension contract |
| Framework có dựa vào cây kế thừa không? | Decorator, DI, serialization, reflection, ORM | Runtime behavior đổi dù test hàm vẫn xanh |

**Trọng tâm của bài:** trước khi sửa hierarchy, ta phải xem **toàn bộ bề mặt hợp đồng của lớp**, không chỉ method gây mùi mã.

## 2. Hợp đồng của ví dụ và giả định về consumer

Ta dùng TypeScript với một storage gateway giả lập. Một `ReportPublisher` nhận báo cáo văn bản, chuẩn hóa ID và tạo đường dẫn có dạng `reports/<id>.txt`. Để theo dõi tác động đến subclass, giả sử một đối tác đã viết `AuditedReportPublisher`, thay đổi đường dẫn và ghi log mỗi khi upload.

Các quy ước **riêng của ví dụ**:

1. `id` sau `trim()` chỉ được chứa chữ Latin, số, gạch dưới và gạch ngang; không rỗng. Đây là quy tắc để tránh key không hợp lệ và việc đưa đường dẫn tự do vào storage.
2. `contents` là chuỗi không rỗng; bài không xử lý mã hóa PDF, network, quyền ghi hoặc giới hạn kích thước.
3. `publish` trả lại key **đã thực sự dùng để upload**; khi validation thất bại, không có upload nào xảy ra.
4. `StorageClient` hỗ trợ `upload`, `remove`, `exists`. Đó là API storage, **không phải** đặc tả mà mọi report publisher mới đều cần.
5. `AuditedReportPublisher` hiện có được phép override `protected reportKey` và `upload`; việc publish qua instance của nó phải gọi đúng những hook ấy.
6. Với giai đoạn tương thích, caller cũ còn có thể dùng các phương thức kế thừa từ `StorageClient`. Chỉ trong phiên bản public API tiếp theo được phép chủ động bỏ các phương thức ấy, với migration đã công bố.

Ví dụ không đề xuất API lưu trữ có khả năng xóa tự do cho sản phẩm thật. Chính sự khác biệt giữa **quy tắc nghiệp vụ mong muốn** và **bề mặt public cũ** làm tình huống migration đáng học.

Các kiểu và helper dùng chung:

```ts
type ReportInput = Readonly<{
  id: string;
  contents: string;
}>;

interface StorageGateway {
  upload(key: string, contents: string): void;
  remove(key: string): void;
  exists(key: string): boolean;
}

function normalizeReport(input: ReportInput): ReportInput {
  const id = input.id.trim();
  if (!/^[A-Za-z0-9_-]+$/.test(id)) {
    throw new Error("INVALID_REPORT_ID");
  }
  if (input.contents.length === 0) {
    throw new Error("EMPTY_REPORT");
  }
  return { id, contents: input.contents };
}

function defaultReportKey(id: string): string {
  return "reports/" + id + ".txt";
}
```

Hàm `normalizeReport` giả định input đã được kiểm tra kiểu tại ranh giới TypeScript. Nếu nhận dữ liệu JSON chưa tin cậy, application boundary phải xác nhận `id` và `contents` là chuỗi trước khi gọi (TypeScript không tự kiểm tra runtime). Việc kiểm tra ID ở đây **không thay thế quyền truy cập** hay giới hạn key ở storage thực.

## 3. Trước refactoring: kế thừa chỉ để dùng `upload()`

Ta bổ sung một lớp `StorageClient` gọi qua `StorageGateway` để ví dụ không phụ thuộc database, mạng hoặc SDK:

```ts
class StorageClient {
  constructor(protected readonly storage: StorageGateway) {}

  upload(key: string, contents: string): void {
    this.storage.upload(key, contents);
  }

  remove(key: string): void {
    this.storage.remove(key);
  }

  exists(key: string): boolean {
    return this.storage.exists(key);
  }
}

class ReportPublisherBefore extends StorageClient {
  protected reportKey(id: string): string {
    return defaultReportKey(id);
  }

  publish(input: ReportInput): string {
    const report = normalizeReport(input);
    const key = this.reportKey(report.id);
    this.upload(key, report.contents);
    return key;
  }
}
```

Vì `ReportPublisherBefore extends StorageClient`, một caller có thể dùng các method không thuộc mục tiêu xuất bản:

```ts
declare const storage: StorageGateway;

const publisher = new ReportPublisherBefore(storage);
publisher.publish({ id: "week_01", contents: "Sales: 120" });

publisher.exists("reports/week_01.txt");  // Hành vi kế thừa.
publisher.remove("reports/week_01.txt");  // API xóa bị lộ.

const client: StorageClient = publisher;    // Quan hệ subtype.
client.upload("other/notes.txt", "hello"); // Hợp lệ về kiểu.
```

**Vấn đề không phải những lời gọi này chắc chắn tồn tại trong production.** Chúng cho thấy API đã *cho phép* điều gì. Trước khi thay `extends`, phải tìm xem có consumer nào **thực sự dựa vào** những khả năng đó không.

### Subclass hiện có dùng `protected` và method override

Một đối tác có thể viết subclass để thêm audit và thay thư mục:

```ts
class AuditedReportPublisherBefore extends ReportPublisherBefore {
  readonly uploadedKeys: string[] = [];

  protected override reportKey(id: string): string {
    return "audited/reports/" + id + ".txt";
  }

  override upload(key: string, contents: string): void {
    this.uploadedKeys.push(key);
    super.upload(key, contents);
  }
}

const audited = new AuditedReportPublisherBefore(storage);
audited.publish({ id: "week_01", contents: "Sales: 120" });
// Upload tới audited/reports/week_01.txt.
// audited.uploadedKeys chứa một phần tử cùng key.
```

Đoạn này tạo ra **hai điểm mở rộng thực tế**:

- `protected reportKey(id)` là hook mà subclass override để chọn key.
- `upload(key, contents)` được gọi theo **dynamic dispatch**: bên trong `publish`, lời gọi `this.upload` phải chạy override của `AuditedReportPublisherBefore`, không đi thẳng vào gateway.

Nếu thay implementation bằng composition nhưng bỏ qua hai điều kiện này, kết quả báo cáo thường vẫn có thể đúng, trong khi **subclass không còn hoạt động như đã cam kết**.

### Hình dạng rủi ro

```mermaid
flowchart TB
  subgraph Legacy["Trước: quan hệ kế thừa và bề mặt API"]
    S["StorageClient: upload/remove/exists"] -->|"extends"| P["ReportPublisherBefore: publish/reportKey"]
    P -->|"extends"| A["AuditedReportPublisherBefore"]
    P --> G["StorageGateway"]
    A -->|"override reportKey + upload"| P
  end
```

Mũi tên `extends` trong sơ đồ thể hiện quan hệ theo mô tả, không phải quy ước UML bắt buộc. Phần cần nhớ là **lớp con nhận toàn bộ API kế thừa** và có thể dựa vào method dispatch của base; đây là hợp đồng rộng hơn chữ ký riêng của `publish`.

## 4. Phản ví dụ: bỏ `extends` ngay và tuyên bố đã refactor xong

Một lời giải ngắn là để publisher tự giữ storage:

```ts
class ReportPublisherDirect {
  constructor(private readonly storage: StorageGateway) {}

  publish(input: ReportInput): string {
    const report = normalizeReport(input);
    const key = defaultReportKey(report.id);
    this.storage.upload(key, report.contents);
    return key;
  }
}
```

Đối với người dùng chỉ gọi `publish` trên báo cáo hợp lệ, kết quả có thể giống hệt. Nhưng nếu coi `ReportPublisherDirect` là bản thay thế **tại chỗ** cho `ReportPublisherBefore` trong một thư viện đã công khai, các consumer khác gặp vấn đề:

```ts
// Các trường hợp sau minh họa code CŨ sẽ không còn compile
// nếu class công khai đổi trực tiếp từ Before sang Direct:
//
// publisher.remove("reports/week_01.txt");
// publisher.exists("reports/week_01.txt");
// const storageClient: StorageClient = publisher;
//
// class PartnerPublisher extends ReportPublisherDirect {
//   protected override reportKey(id: string) { ... }
//   override upload(key: string, contents: string) { ... }
// }
```

Ngoài lỗi compile, code JavaScript tiêu thụ bản build mới có thể không kiểm tra kiểu tại thời điểm chạy. Nếu nó gọi `publisher.remove(...)`, lỗi giờ là method không tồn tại. Nếu dùng `publisher instanceof StorageClient` để chọn đường xử lý, điều kiện trở thành `false`. Nếu framework dựa vào metadata của hierarchy hoặc một plugin dùng `super.upload`, hành vi cũng có thể đổi.

**Đây không phải lý do phải giữ mọi quan hệ kế thừa mãi mãi.** Mục tiêu dài hạn vẫn có thể là `ReportPublisherDirect` không mang API storage. Nhưng việc thay ngay public class là **breaking change** nếu hợp đồng kế thừa đang được consumer dùng. Cần phân biệt:

- **Đích thiết kế sạch hơn:** publisher chỉ công khai `publish` và sở hữu một thành phần biết ghi.
- **Cơ chế chuyển đổi an toàn:** bảo toàn điểm gọi của consumer cũ trong thời gian hỗ trợ, đánh dấu deprecation, cung cấp API mới và có kế hoạch loại bỏ.

Một bài refactor đạt chất lượng không chỉ đo “có còn `extends` hay không”, mà còn kiểm tra **những gì consumer thật sự nhìn thấy và trải nghiệm**.

## 5. Tách lõi bằng composition, giữ compatibility adapter có chủ đích

Ta tách trách nhiệm xuất bản vào một lõi **không kế thừa StorageClient**. Lõi nhận đúng hai capability nó cần: tạo key và upload. Việc truyền hàm vào constructor cho phép giữ điểm mở rộng của subclass cũ qua một adapter.

```ts
type UploadReport = (key: string, contents: string) => void;
type ReportKeyFactory = (id: string) => string;

class ReportPublisherCore {
  constructor(
    private readonly uploadReport: UploadReport,
    private readonly reportKey: ReportKeyFactory = defaultReportKey
  ) {}

  publish(input: ReportInput): string {
    const report = normalizeReport(input);
    const key = this.reportKey(report.id);
    this.uploadReport(key, report.contents);
    return key;
  }
}
```

**Lõi mới** không có `remove`, `exists`, `super` hay `StorageClient`. Nó chỉ biết một operation ghi và một cách tạo key. Với code mới do nhóm sở hữu, bootstrap có thể dùng trực tiếp:

```ts
function buildNewPublisher(storage: StorageGateway): ReportPublisherCore {
  return new ReportPublisherCore(
    (key, contents) => storage.upload(key, contents)
  );
}

const fresh = buildNewPublisher(storage);
fresh.publish({ id: "week_01", contents: "Sales: 120" });

// fresh.remove("..."); // API lõi không cung cấp thao tác xóa.
```

Tuy nhiên, nếu `ReportPublisherBefore` đã là public class, ta chưa thể đổi mọi consumer sang lõi mới trong một phiên bản tương thích. Giải pháp giai đoạn là một **compatibility adapter** mang hợp đồng cũ và chuyển phần việc xuất bản vào lõi mới:

```ts
class ReportPublisherCompat extends StorageClient {
  private readonly core: ReportPublisherCore;

  constructor(storage: StorageGateway) {
    super(storage);
    this.core = new ReportPublisherCore(
      (key, contents) => this.upload(key, contents),
      (id) => this.reportKey(id)
    );
  }

  protected reportKey(id: string): string {
    return defaultReportKey(id);
  }

  publish(input: ReportInput): string {
    return this.core.publish(input);
  }
}

class AuditedReportPublisherCompat extends ReportPublisherCompat {
  readonly uploadedKeys: string[] = [];

  protected override reportKey(id: string): string {
    return "audited/reports/" + id + ".txt";
  }

  override upload(key: string, contents: string): void {
    this.uploadedKeys.push(key);
    super.upload(key, contents);
  }
}
```

**Điểm quyết định nằm ở hai callback trong adapter:**

```ts
// Trong constructor của ReportPublisherCompat:
// (key, contents) => this.upload(key, contents)
// (id) => this.reportKey(id)
```

Hai lambda gọi `this.upload` và `this.reportKey` **khi publish được thực hiện**, không chốt cứng implementation của lớp cha lúc tạo object. Vì thế override của subclass tiếp tục được gọi. Trong ví dụ các callback không bị thực thi trong constructor, nên không gọi method override trước khi phần khởi tạo của subclass hoàn tất. Nếu một implementation thật gọi hook **ngay trong constructor**, đây là nguy cơ riêng về thứ tự khởi tạo cần kiểm tra.

`ReportPublisherCompat` **vẫn extends StorageClient** và còn làm lộ `remove`, `exists`. Điều này là **chi phí tương thích tạm thời**, không phải ta đã xóa sạch Inappropriate Inheritance khỏi mọi API ngay lập tức. Lợi ích của giai đoạn này là lõi nghiệp vụ mới đã dùng composition, còn bề mặt cũ được cô lập trong adapter để chờ migration.

### Vấn đề đặt tên khi triển khai thư viện thật

Các tên `Before`, `Core`, `Compat` là **tên trình bày trong bài** để hai phiên bản có thể xuất hiện cạnh nhau. Khi phát hành thư viện thật, nếu consumer đang import `ReportPublisher`, adapter tương thích có thể cần tiếp tục được export **dưới đúng tên `ReportPublisher`**; lớp lõi có thể mang tên mới như `ReportPublication` hoặc `ReportPublisherCore`. Đổi export từ `ReportPublisher` sang `ReportPublisherCompat` ngay lập tức cũng có thể là breaking change, dù hành vi nội bộ đã được bảo vệ.

Trong một bản release sau khi migration hoàn tất, có thể thiết kế `ReportPublisher` công khai **không còn kế thừa StorageClient**. Đó là thay đổi version/hợp đồng riêng, không nên tráo ngầm vào cùng một bản vá chỉ sửa code smell.

### Vì sao adapter tương thích không phải Middle Man vô nghĩa?

Ở giai đoạn này, adapter thực hiện một trách nhiệm có thể diễn đạt rõ: **duy trì hợp đồng public/protected của các consumer cũ**, trong khi chuyển cài đặt xuất bản sang lõi mới. Nó có thể chứa ít code nhưng có ràng buộc tương thích, có test về method override và có thời hạn hỗ trợ.

Một adapter sống **mãi mãi** dù không còn consumer cần sẽ lại trở thành ứng viên Middle Man/Speculative Generality. Khi có bằng chứng deprecation đã hoàn tất, có thể xóa nó theo kế hoạch. Giá trị của một lớp phụ thuộc nhiệm vụ thực tế, không phụ thuộc số dòng.

## 6. So sánh dependency graph, API và hành vi dispatch

```mermaid
flowchart TB
  subgraph Before["Trước"]
    BC["StorageClient"] -->|"base của"| BP["ReportPublisherBefore"]
    BP -->|"base của"| BA["AuditedReportPublisherBefore"]
    BP --> BG["StorageGateway"]
  end
  subgraph Transitional["Giai đoạn chuyển đổi"]
    TC["StorageClient"] -->|"base giữ cho compat"| TP["ReportPublisherCompat"]
    TP -->|"base của"| TA["AuditedReportPublisherCompat"]
    TP --> CORE["ReportPublisherCore: composition"]
    CORE -->|"callback upload/key"| TP
    TP --> TG["StorageGateway"]
  end
  subgraph Target["Đích với client mới"]
    NEW["New client"] --> C2["ReportPublisherCore"]
    C2 -->|"UploadReport"| G2["StorageGateway"]
  end
```

Đối với **client mới**, phụ thuộc vào `ReportPublisherCore` hoặc một interface xuất bản có nghĩa; code không cần biết `StorageClient`. Đối với **client cũ**, adapter vẫn giữ API và dynamic dispatch để tránh hồi quy trong giai đoạn hỗ trợ.

| Khía cạnh | `ReportPublisherBefore` | `ReportPublisherCore` | `ReportPublisherCompat` |
| --- | --- | --- | --- |
| `publish(input)` | Có | Có | Có |
| `upload/remove/exists` public | Được kế thừa | **Không có** | Giữ qua kế thừa |
| `protected reportKey` | Có, subclass override | Không có điểm mở rộng class | Giữ cho subclass cũ |
| Override `upload` qua `this.upload` | Được gọi | Không áp dụng | Được gọi qua callback |
| `instanceof StorageClient` | `true` | `false` | `true` |
| Cần `StorageGateway` khi tạo | Có | Chỉ cần callback upload | Có |
| Phụ thuộc vào class cha | Có | **Không** | Có, để tương thích |
| Phù hợp cho consumer mới | Mang API thừa | Gọn theo capability | Chủ yếu dùng trong migration |

**Đọc đúng bảng:** `ReportPublisherCore` không phải **drop-in replacement** cho mọi consumer của `ReportPublisherBefore`. Nó có cùng method `publish`, nhưng **không cùng hợp đồng mở rộng/kiểu con**. Việc làm rõ điều đó giúp tránh gọi một breaking change là refactoring thuần.

## 7. Kiểm kê API công khai trước khi sửa hierarchy

Trong thư viện hoặc module có người dùng khác, **bề mặt tương thích** lớn hơn những method được viết trực tiếp trong lớp:

| Bề mặt cần kiểm kê | Ví dụ trong bài | Điều có thể hỏng khi bỏ `extends` |
| --- | --- | --- |
| **Public methods kế thừa** | `upload`, `remove`, `exists` | Caller cũ không compile hoặc lỗi runtime |
| **Public methods riêng** | `publish` | Chữ ký, return value, lỗi hoặc validation order thay đổi |
| **Protected hooks** | `reportKey` | Subclass không còn override, hook không được gọi |
| **Protected state** | `storage` của `StorageClient` | Subclass đọc `this.storage` không còn compile |
| **Constructor contract** | `new ReportPublisher(storage)` | Tham số, overload hoặc cách DI tạo instance đổi |
| **`super` calls** | `super.upload(key, body)` | Mất method base hoặc thay thứ tự hành vi |
| **Dynamic dispatch** | `this.upload` trong `publish` | Override ở subclass bị bỏ qua nếu gọi gateway trực tiếp |
| **Quan hệ kiểu** | `ReportPublisher extends StorageClient` | Không còn gán được ở nơi đòi `StorageClient` |
| **Runtime identity** | `instanceof StorageClient` | Phân nhánh, registry hoặc kiểm tra kiểu chạy khác |
| **Static members** | Method/static constants của base (nếu có) | Method kế thừa ở constructor có thể biến mất |
| **Metadata/framework** | Decorators, DI tokens, ORM/serialization | Framework không nhận lớp hoặc dùng scope khác |
| **Public exports** | Import tên `ReportPublisher` | Thay tên export làm consumer không build |
| **Generic constraints** | `T extends StorageClient` | Type inference/overload của consumer thay |
| **Hành vi lỗi** | Upload ném lỗi, key invalid | Loại lỗi, thời điểm và side effect thay đổi |

**Đừng chỉ quét code bên trong repository** nếu thư viện có plugin/SDK consumer bên ngoài. Cần đọc tài liệu mở rộng, số phiên bản đang hỗ trợ, entrypoints, extension examples và những hợp đồng công khai đã được cam kết. Nếu không biết chắc có consumer ngoài hay không, hãy ghi **giới hạn bằng chứng** thay vì kết luận “không ai dùng”.

### Source compatibility, runtime compatibility và binary compatibility

Các từ “tương thích” có nhiều nghĩa:

- **Source compatibility:** mã nguồn TypeScript hiện có còn type-check/build khi dùng bản mới không? Bỏ `upload` hoặc `protected reportKey` có thể phá source của subclass.
- **Runtime/behavior compatibility:** JavaScript đã biên dịch hoặc client chạy động có còn gọi đúng method, nhận cùng lỗi, cùng dispatch và `instanceof` như trước không?
- **Binary/ABI compatibility:** trong nền tảng có liên kết nhị phân như Java/JVM hoặc .NET, đổi base class, virtual method hay constructor có thể làm code đã biên dịch không tương thích dù chưa biên dịch lại. Cần dùng công cụ so sánh API/binary của nền tảng tương ứng, không suy ra từ ví dụ TypeScript.
- **Semantic compatibility:** consumer có nhận cùng nghĩa nghiệp vụ và side effect không, kể cả khi chữ ký không đổi? Ví dụ cùng `publish` nhưng không gọi override audit là **khác hành vi**.

TypeScript biên dịch thành JavaScript, nên **không nên gán cơ chế ABI của JVM cho ví dụ này**. Nhưng trong TypeScript/JavaScript vẫn có sự khác biệt giữa kiểm tra tại lúc biên dịch và code JavaScript hoạt động khi chạy. Các hệ thống có native addon, plugin hay metadata runtime có thể có các ràng buộc bổ sung.

### Các giả định ẩn qua `super` và override

Với `AuditedReportPublisherBefore`:

```ts
override upload(key: string, contents: string): void {
  this.uploadedKeys.push(key);
  super.upload(key, contents);
}
```

Phép gọi `super.upload` không phải một lời gọi đến “một function độc lập”. Nó dựa vào **một method trong prototype chain của lớp cha**. Nếu đổi lớp cha trực tiếp thành một class không có `upload`, subclass hiện tại không còn compile; nếu một cách dàn xếp khác cho subclass chạy nhưng `publish` gọi `storage.upload` trực tiếp, override sẽ không được gọi.

Vì thế khi chuyển kế thừa sang delegation, phải xác định **hook cũ là hợp đồng cần giữ** hay là chi tiết không được hỗ trợ. Nếu cần giữ trong thời gian tương thích, adapter ở mục 5 là một cách minh họa để bảo toàn dispatch. Nếu quyết định bỏ hook, đó là **thay đổi API có kế hoạch** và phải được truyền thông tới tác giả subclass.

## 8. Đánh giá khả năng thay thế và lý do thay đổi

Liskov Substitution Principle (LSP) có thể diễn giải thực dụng: nơi đang dùng hợp đồng của base phải tiếp tục hoạt động đúng khi nhận một subtype, không cần biết nó là lớp con đặc biệt. **LSP không yêu cầu mọi subclass có code giống base**, nhưng không được làm suy yếu những cam kết mà client hợp lệ đang dựa vào.

Một dấu hiệu rất rõ của Inappropriate Inheritance:

```ts
class ReadOnlyStorageClient extends StorageClient {
  override upload(_key: string, _contents: string): void {
    throw new Error("UPLOAD_NOT_SUPPORTED");
  }
}
```

Nếu `StorageClient.upload` được công khai với hợp đồng “ghi thành công khi request hợp lệ và backend sẵn sàng”, subtype luôn ném `UPLOAD_NOT_SUPPORTED` đã **tăng tiền điều kiện hoặc làm yếu hậu điều kiện** so với base. Code nhận `StorageClient` có thể gọi `upload` hợp lệ nhưng bị bất ngờ. Đây là tín hiệu mạnh rằng hierarchy mang khả năng không đúng cho tất cả subtype.

Tuy vậy, kiểm tra LSP cần dựa vào **hợp đồng thật**. Nếu base được định nghĩa cho phép operation không được hỗ trợ và client bắt buộc xử lý một capability check, vấn đề có thể khác. Không thể kết luận vi phạm chỉ từ việc thấy `throw` mà chưa biết preconditions, error contract và những giới hạn đã được công bố.

### Bảng đánh giá hợp đồng subtype

| Khía cạnh | Điều phải giữ khi thay subtype | Ví dụ rủi ro |
| --- | --- | --- |
| Tiền điều kiện | Subtype không đòi hỏi điều kiện mạnh hơn base đã hứa | Base cho mọi key hợp lệ, subtype chỉ nhận key có tiền tố đặc biệt |
| Hậu điều kiện | Subtype bảo đảm ít nhất những gì base đã hứa | Base lưu thành công, subtype chỉ log mà không ghi |
| Bất biến | Bất biến của object và base contract vẫn đúng | Lớp con đổi field khiến trạng thái base không hợp lệ |
| Error semantics | Lỗi thuộc hợp đồng và khả năng xử lý của caller | Thay một lỗi có nghĩa bằng `UNSUPPORTED` cho thao tác bắt buộc |
| Side effects | Những tác dụng phụ mà contract dựa vào không bị bỏ qua | Override audit không còn chạy sau refactor |
| Lifecycle | Khởi tạo, dọn dẹp, close/ dispose đúng hợp đồng | Subclass phải dùng tài nguyên đã bị base đóng |

Với `ReportPublisherBefore`, vấn đề chủ yếu là **phơi bày một contract rộng hơn vai trò publisher**. Một subclass có thể vẫn làm đúng mọi điều base yêu cầu, nhưng việc được coi là `StorageClient` khiến API công khai mang các khả năng không tương ứng với nghiệp vụ. Tránh suy luận “cứ kế thừa sai vai trò thì chắc chắn mọi subclass đang vi phạm LSP”; cần kiểm chứng mức độ sai theo hợp đồng và consumer.

### Hướng thay thế: capability thay vì kế thừa cả API

Nếu một publisher chỉ cần khả năng ghi, có thể dùng interface hẹp:

```ts
interface UploadCapability {
  upload(key: string, contents: string): void;
}

class CapabilityReportPublisher {
  constructor(private readonly writer: UploadCapability) {}

  publish(input: ReportInput): string {
    const report = normalizeReport(input);
    const key = defaultReportKey(report.id);
    this.writer.upload(key, report.contents);
    return key;
  }
}
```

Hợp đồng này rõ hơn `StorageClient` nếu consumer mới không cần `remove`, `exists`. Có thể truyền một `StorageGateway` hiện tại vì nó có method `upload` tương ứng; TypeScript hỗ trợ **structural typing** cho dạng interface. Nhưng với một SDK đã công khai base class, việc đổi chữ ký constructor và quan hệ subtype vẫn cần xem xét migration. Interface mới giúp làm sạch **API hướng tới tương lai**, không tự xóa nghĩa vụ tương thích của API cũ.

## 9. Characterization tests cho hành vi xuất bản hiện hành

Trước khi thay một hierarchy, ta cần bảo vệ **hành vi được phép** chứ không chỉ cấu trúc mới. Ví dụ Vitest dùng một fake storage có thể quan sát việc upload, remove và exists. Các khai báo TypeScript ở các phần trước được giả định nằm trong cùng test module hoặc được import thích hợp.

```ts
import { describe, expect, it } from "vitest";

class InMemoryStorage implements StorageGateway {
  readonly objects = new Map<string, string>();
  readonly uploads: Array<Readonly<{
    key: string;
    contents: string;
  }>> = [];
  readonly removals: string[] = [];

  upload(key: string, contents: string): void {
    this.uploads.push({ key, contents });
    this.objects.set(key, contents);
  }

  remove(key: string): void {
    this.removals.push(key);
    this.objects.delete(key);
  }

  exists(key: string): boolean {
    return this.objects.has(key);
  }
}

type LegacyPublisherContract = StorageClient & {
  publish(input: ReportInput): string;
};

const legacyVariants: Array<{
  name: string;
  create(storage: StorageGateway): LegacyPublisherContract;
}> = [
  {
    name: "trước: ReportPublisherBefore",
    create: (storage) => new ReportPublisherBefore(storage),
  },
  {
    name: "tương thích: ReportPublisherCompat",
    create: (storage) => new ReportPublisherCompat(storage),
  },
];

for (const variant of legacyVariants) {
  describe(variant.name, () => {
    it("xuất đúng key và contents một lần", () => {
      const store = new InMemoryStorage();
      const publisher = variant.create(store);

      const key = publisher.publish({
        id: " week_01 ",
        contents: "Sales: 120",
      });

      expect(key).toBe("reports/week_01.txt");
      expect(store.uploads).toEqual([{
        key: "reports/week_01.txt",
        contents: "Sales: 120",
      }]);
      expect(store.objects.get(key)).toBe("Sales: 120");
    });

    it("vẫn là StorageClient trong giai đoạn compat", () => {
      const publisher = variant.create(new InMemoryStorage());
      expect(publisher).toBeInstanceOf(StorageClient);
    });

    it("vẫn có các phương thức public được kế thừa", () => {
      const store = new InMemoryStorage();
      const publisher = variant.create(store);

      publisher.upload("reports/extra.txt", "Extra");
      expect(publisher.exists("reports/extra.txt")).toBe(true);
      publisher.remove("reports/extra.txt");
      expect(publisher.exists("reports/extra.txt")).toBe(false);
      expect(store.removals).toEqual(["reports/extra.txt"]);
    });

    it("ID sai không thực hiện upload", () => {
      const store = new InMemoryStorage();
      const publisher = variant.create(store);

      for (const id of ["", "  ", "../secret", "bad/name"]) {
        expect(() => publisher.publish({ id, contents: "ok" }))
          .toThrow("INVALID_REPORT_ID");
      }
      expect(store.uploads).toEqual([]);
    });

    it("nội dung rỗng bị từ chối trước khi ghi", () => {
      const store = new InMemoryStorage();
      const publisher = variant.create(store);

      expect(() => publisher.publish({ id: "valid", contents: "" }))
        .toThrow("EMPTY_REPORT");
      expect(store.uploads).toEqual([]);
    });

    it("lỗi storage được trả nguyên vẹn", () => {
      const failed = new Error("STORAGE_UNAVAILABLE");
      const store: StorageGateway = {
        upload() { throw failed; },
        remove() {},
        exists() { return false; },
      };
      const publisher = variant.create(store);

      let caught: unknown;
      try {
        publisher.publish({ id: "valid", contents: "ok" });
      } catch (error) {
        caught = error;
      }
      expect(caught).toBe(failed);
    });
  });
}
```

**Ý nghĩa của nhóm test này:** một adapter tương thích có thể vẫn có **hợp đồng rộng không mong muốn** ở giai đoạn chuyển tiếp, nhưng phải duy trì nó nếu đây là public API đã cam kết. Các ca `upload/remove/exists` không phải khuyến nghị giữ khả năng xóa trên publisher mới; chúng là **regression tests cho client cũ** cho tới khi hợp đồng được bỏ theo phiên bản.

### Test riêng cho lõi mới

`ReportPublisherCore` không có phương thức storage ngoài chức năng xuất bản. Test chỉ kiểm tra capability được hứa:

```ts
describe("ReportPublisherCore", () => {
  it("chỉ dùng capability upload cần thiết", () => {
    const store = new InMemoryStorage();
    const core = new ReportPublisherCore(
      (key, contents) => store.upload(key, contents)
    );

    expect(core.publish({
      id: "weekly",
      contents: "Report body",
    })).toBe("reports/weekly.txt");
    expect(store.uploads).toEqual([{
      key: "reports/weekly.txt",
      contents: "Report body",
    }]);
    expect(core).not.toBeInstanceOf(StorageClient);
    expect("remove" in core).toBe(false);
    expect("exists" in core).toBe(false);
  });

  it("không gọi writer khi validation thất bại", () => {
    let writes = 0;
    const core = new ReportPublisherCore(() => {
      writes += 1;
    });
    expect(() => core.publish({
      id: "invalid/path",
      contents: "body",
    })).toThrow("INVALID_REPORT_ID");
    expect(writes).toBe(0);
  });

  it("writer lỗi thì không trả key thành công", () => {
    const error = new Error("WRITE_FAILED");
    const core = new ReportPublisherCore(() => {
      throw error;
    });
    let caught: unknown;
    try {
      core.publish({ id: "valid", contents: "body" });
    } catch (value) {
      caught = value;
    }
    expect(caught).toBe(error);
  });
});
```

Với consumer mới, việc `core` không có `remove` là một **quyết định API đúng chủ đích**. Với consumer cũ, việc mất `remove` trước ngày migration lại là breaking change. Cùng một hành vi “không có method xóa” có thể là ưu điểm hoặc hồi quy, tùy ranh giới và thời điểm áp dụng.

## 10. Kiểm thử lớp con hiện có: override và `super`

Đây là nhóm test thường bị thiếu khi một người chỉ quan tâm đến class đang được sửa. Một lớp con có thể nhận đúng key từ `publish` nhưng **bỏ mất audit**, hoặc audit chạy hai lần do adapter lắp callback sai.

Ta chạy cùng hợp đồng trên hai subclass:

```ts
type AuditedPublisherContract = LegacyPublisherContract & {
  readonly uploadedKeys: string[];
};

const auditedVariants: Array<{
  name: string;
  create(storage: StorageGateway): AuditedPublisherContract;
}> = [
  {
    name: "subclass cũ",
    create: (storage) => new AuditedReportPublisherBefore(storage),
  },
  {
    name: "subclass qua adapter tương thích",
    create: (storage) => new AuditedReportPublisherCompat(storage),
  },
];

for (const variant of auditedVariants) {
  describe(variant.name, () => {
    it("giữ protected reportKey và override upload", () => {
      const store = new InMemoryStorage();
      const publisher = variant.create(store);

      const key = publisher.publish({
        id: "monthly",
        contents: "Month report",
      });

      expect(key).toBe("audited/reports/monthly.txt");
      expect(publisher.uploadedKeys).toEqual([key]);
      expect(store.uploads).toEqual([{
        key,
        contents: "Month report",
      }]);
      expect(store.exists(key)).toBe(true);
    });

    it("publish hai lần gọi override mỗi lần đúng một lần", () => {
      const store = new InMemoryStorage();
      const publisher = variant.create(store);

      publisher.publish({ id: "a", contents: "A" });
      publisher.publish({ id: "b", contents: "B" });

      expect(publisher.uploadedKeys).toEqual([
        "audited/reports/a.txt",
        "audited/reports/b.txt",
      ]);
      expect(store.uploads).toHaveLength(2);
    });

    it("validation lỗi không đi qua override upload", () => {
      const store = new InMemoryStorage();
      const publisher = variant.create(store);

      expect(() =>
        publisher.publish({ id: "../bad", contents: "body" })
      ).toThrow("INVALID_REPORT_ID");
      expect(publisher.uploadedKeys).toEqual([]);
      expect(store.uploads).toEqual([]);
    });

    it("các method kế thừa vẫn có thể được gọi", () => {
      const store = new InMemoryStorage();
      const publisher = variant.create(store);

      publisher.upload("reports/other.txt", "other");
      expect(publisher.uploadedKeys).toEqual(["reports/other.txt"]);
      expect(publisher.exists("reports/other.txt")).toBe(true);
      publisher.remove("reports/other.txt");
      expect(publisher.exists("reports/other.txt")).toBe(false);
    });
  });
}
```

Các test trên kiểm tra **đúng điểm mở rộng**, không chỉ đầu ra chung của `publish`:

- `reportKey` của subclass được gọi: key có tiền tố `audited/`.
- `upload` override được gọi **một lần** cho mỗi lời gọi `publish`.
- Override tiếp tục có thể dùng `super.upload` và ghi qua gateway.
- Validation xảy ra trước ghi/audit.
- Những method kế thừa còn được giữ cho consumer legacy.

Một rủi ro tinh tế: nếu refactor dùng `new ReportPublisherCore(storage.upload.bind(storage))` ngay bên trong compatibility class, nó sẽ **bỏ qua `this.upload`** và mọi subclass override `upload`. Test happy path của lớp thường không phát hiện; test subclass mới phát hiện được.

### Audit ở ví dụ ghi nhận *ý định*, không chứng minh ghi thành công

Subclass hiện ghi key **trước** `super.upload`. Nếu storage ném lỗi, `uploadedKeys` vẫn có thể chứa key đã thử ghi. Vì đó là hành vi của mã cũ, adapter hiện giữ nguyên thứ tự. Nếu nghiệp vụ thật yêu cầu audit **chỉ sau khi ghi thành công**, phải sửa subclass hoặc thiết kế audit theo hợp đồng mới và test riêng; đó là thay đổi semantics, không được tự nhập vào một refactoring thuần.

## 11. Các thay đổi nguy hiểm ít thấy trong test happy path

### 11.1. Thay `instanceof` và quan hệ subtype

Giả sử một plugin registry đang nhận `StorageClient` và kiểm tra:

```ts
function isStorageClient(value: unknown): value is StorageClient {
  return value instanceof StorageClient;
}

const store = new InMemoryStorage();

isStorageClient(new ReportPublisherBefore(store)); // true
isStorageClient(buildNewPublisher(store));         // false
isStorageClient(new ReportPublisherCompat(store)); // true
```

Đây là **thay đổi runtime**, không chỉ một cảnh báo của TypeScript. Nếu hệ thống cũ phân nhánh theo `instanceof` để quyết định quyền, plugin hoặc routing, thay base class sẽ làm đường chạy đổi. Đó có thể là phụ thuộc thiết kế cần loại bỏ về lâu dài, nhưng vẫn phải **kiểm kê và thay thế rõ ràng**; không thể coi việc điều kiện chuyển từ true sang false là chi tiết không đáng kể.

Một lựa chọn migration có thể là cho plugin đăng ký một **capability interface/explicit token** thay vì đoán hành vi từ cây prototype. Nhưng interface của TypeScript không tồn tại ở runtime để dùng trực tiếp với `instanceof`. Nếu cần nhận diện tại runtime, hãy dùng token/registry, type guard dựa trên giao thức hoặc cơ chế framework được thiết kế và kiểm chứng.

### 11.2. Đổi constructor và thứ tự khởi tạo

Nếu `ReportPublisher` đang nhận `StorageGateway` và subclass gọi `super(storage)`, chuyển sang constructor nhận hai callback có thể khiến:

```ts
// Minh họa consumer cũ đang dựa vào constructor hiện có:
class PartnerPublisher extends ReportPublisherBefore {
  constructor(
    storage: StorageGateway,
    private readonly tenantId: string
  ) {
    super(storage);
  }
}
```

không còn compile khi thay `extends` sang lớp có constructor khác. Nếu cố hỗ trợ nhiều overload, phải kiểm tra signature và thứ tự gọi `super`. Trong JavaScript, việc gọi method override từ constructor base có thể nhìn thấy field của subclass **chưa được khởi tạo**; điều này càng cần được xem xét khi gắn callback hoặc lifecycle hook mới.

Trong adapter ở mục 5, callback chỉ thực thi lúc `publish`, không chạy trong `super(storage)` hoặc ngay lúc tạo `core`, nên tránh được rủi ro cụ thể ấy. **Không suy rộng** điều này cho mọi loại adapter: nếu constructor mới đăng ký callback và hệ thống ngoài gọi ngay lập tức, vẫn phải xem reentrancy và thứ tự khởi tạo.

### 11.3. `protected` không phải “internal” nếu subclass ngoài đang dùng

Trong TypeScript, `protected storage` và `protected reportKey` không nằm trong API public cho code bất kỳ. Nhưng **subclass có quyền truy cập theo hợp đồng kiểu**, và nếu thư viện khuyến khích người dùng kế thừa thì chúng là **extension surface**.

Ví dụ một plugin có thể dùng:

```ts
class BackupReportPublisher extends ReportPublisherBefore {
  protected override reportKey(id: string): string {
    return "backup/reports/" + id + ".txt";
  }

  uploadBackup(key: string, contents: string): void {
    // Lớp con biết storage do base cung cấp.
    this.storage.upload(key, contents);
  }
}
```

Khi chuyển public base sang `ReportPublisherCore`, cả `reportKey` lẫn `storage` có thể biến mất, dù method `publish` vẫn còn. Một compatibility adapter phải bảo vệ các hook mà thư viện đã hứa, hoặc cung cấp **extension API mới** cùng lộ trình chuyển đổi. Đổi tên một field `protected` có thể là breaking change về source nếu subclass ngoài đang sử dụng nó.

### 11.4. Interface trùng phương thức chưa chắc thay được nominal inheritance

TypeScript thường kiểm tra object theo hình dạng (structural typing), nhưng các lớp có thành viên `private`/`protected` có ràng buộc tương thích đặc biệt. Một object mới có method `upload/remove/exists` giống tên chưa chắc được coi là `StorageClient` trong mọi ngữ cảnh kiểu, nhất là khi base chứa `protected storage`.

Ngay cả nếu ép kiểu để compiler yên lặng, `instanceof` và cách resolve `super` vẫn có thể khác. **Không dùng `as unknown as StorageClient` để che một migration không tương thích.**

### 11.5. Override có side effect hoặc điều kiện bổ sung

Một subclass ngoài có thể override `publish`, `upload` hoặc `reportKey` để:

- ghi audit, metrics hoặc trace;
- thêm tiền tố tenant vào key;
- áp dụng mã hóa hoặc kiểm tra quyền trước upload;
- thực hiện cache, retry hoặc bọc lỗi của backend;
- tạo key theo version hoặc khu vực lưu trữ.

Không thể biết chúng chỉ bằng test của class gốc. Nếu cấu trúc cũ cố ý cho phép override, phải kiểm tra các extension points được tài liệu hóa và hợp đồng cần bảo vệ. Việc chuyển trực tiếp sang `storage.upload` có thể lách audit hoặc phân vùng tenant, gây vấn đề **bảo mật và tính toàn vẹn dữ liệu** chứ không chỉ khác log.

### 11.6. Metadata, DI và serialization

Một framework có thể đăng ký provider dựa trên class name, decorator, base type hoặc constructor injection. Khi hierarchy thay đổi, có thể:

- không tìm thấy binding/DI token;
- mất interceptor, transaction hoặc permission decorator được kế thừa;
- thay cách serialize, hydrate hoặc đọc metadata;
- đổi lifecycle/scope và thứ tự dispose;
- không load được plugin dựa trên runtime reflection.

Những điều này **không khẳng định mọi framework đều làm như thế**. Chúng là câu hỏi cần kiểm tra bằng tài liệu và integration tests của **framework thật**. Bài không giả định một framework cụ thể nên không bịa ra annotation hoặc hành vi kế thừa metadata nào.

### 11.7. Xóa phương thức kế thừa có thể là cải thiện bảo mật nhưng vẫn breaking

Việc publisher mới không cho `remove` là hướng tốt nếu business role không được phép xóa file. Nhưng nếu consumer cũ gọi `publisher.remove`, xóa method làm họ lỗi. Có thể cần:

1. Giữ adapter cũ cho consumer chưa chuyển.
2. Cung cấp `StorageAdminService` hoặc capability xóa có phân quyền rõ cho consumer **được phép**.
3. Chuyển các consumer hợp lệ sang API mới.
4. Ngăn consumer không có quyền qua ranh giới bảo mật thực sự, không chỉ bằng việc thiếu method trong TypeScript.

**Ẩn method khỏi type không phải cơ chế authorization đáng tin cậy.** Nếu backend vẫn cho xóa key khi có credential, phải bảo vệ ở gateway/API/service. Loại bỏ kế thừa có thể giúp API dễ dùng đúng hơn, nhưng không tự thay thế kiểm tra quyền.

## 12. Chiến lược phát hành: thay đổi nội bộ hay phá API công khai?

Trước khi chọn patch version, minor version hoặc major version, phải xác định **hợp đồng đã công khai và chính sách tương thích của dự án**. Một số nguyên tắc thực dụng:

| Hoàn cảnh | Hướng an toàn thường gặp | Vì sao |
| --- | --- | --- |
| Class chỉ dùng nội bộ, mọi caller cùng repo | Có thể đổi trực tiếp sang composition trong một PR | Có thể biên dịch và kiểm tra toàn bộ caller |
| Public class nhưng không chủ động hỗ trợ subclass | Vẫn kiểm tra method kế thừa, runtime và export | Caller có thể dùng API công khai dù docs không khuyến khích |
| Public class có extension hooks `protected` được tài liệu hóa | Compatibility adapter + migration | Subclass ngoài có thể dùng override và `super` |
| Plugin ngoài tự phát nhưng không rõ người dùng | Kiểm kê telemetry/cộng đồng và công bố thay đổi | Không có bằng chứng đầy đủ để khẳng định an toàn |
| Muốn xóa inherited methods khỏi API chính thức | Thường cần breaking-version theo chính sách versioning | Consumer cũ có thể không build/chạy |
| Duy trì hai cách dùng trong một giai đoạn | Đánh dấu legacy/deprecated, giới thiệu API mới | Cho người dùng cơ hội chuyển |
| Hợp đồng runtime/ABI của Java/.NET | Dùng công cụ kiểm tra compatibility phù hợp nền tảng | Build lại source có thể không đủ bảo vệ code đã biên dịch |

**SemVer** có thể là một phần của chính sách phát hành, nhưng không tự trả lời mọi vấn đề: một dự án vẫn ở phiên bản chưa ổn định, một SDK nội bộ có phát hành lockstep hoặc một thư viện đã hứa tương thích nhị phân có thể có nghĩa vụ khác nhau. Điều quan trọng là **đánh giá tác động thật** rồi áp dụng chính sách versioning của dự án, không đổi major theo thói quen cũng không che breaking change trong patch.

### Mẫu bảng migration cho từng nhóm consumer

| Consumer | Đường dùng cũ | Đường dùng mới | Thời điểm/công việc |
| --- | --- | --- | --- |
| Dịch vụ chỉ xuất báo cáo | `new ReportPublisher(storage).publish(...)` | `ReportPublisherCore` hoặc API publisher hẹp | Chuyển sớm, giữ output contract |
| Plugin override `reportKey` | Subclass `ReportPublisher` | Truyền `ReportKeyFactory` hoặc cấu hình key | Test key, collision, tenant isolation |
| Plugin override `upload` | `super.upload` và audit | Truyền `UploadReport`/decorator upload | Bảo toàn thứ tự audit và lỗi |
| Consumer dùng `remove/exists` | Method kế thừa trên publisher | Dùng storage capability/service được cấp quyền | Xác minh quyền và đường gọi thay thế |
| Framework resolve theo base type | `instanceof StorageClient`/DI token | Explicit publisher contract hoặc token mới | Integration test, sửa registration |
| SDK client dùng tên export cũ | Import `ReportPublisher` | Adapter legacy hoặc tên mới công bố | Deprecation, docs và version policy |

Các dòng trong bảng phải được gắn với **consumer thực tế** khi triển khai. Không có nghĩa mọi hệ thống đều phải hỗ trợ các loại plugin ấy; nếu không có nhóm consumer tương ứng, có thể bỏ qua đường migration đó sau khi xác minh.

### Deprecation không đồng nghĩa đã ngừng hoạt động

Đánh dấu `@deprecated` hoặc thêm chú thích trong tài liệu chỉ giúp người dùng biết nên chuyển; nó **không bảo đảm** mọi consumer đã chuyển. Nếu một subclass bên ngoài bị build lại sau khi xóa hook, họ vẫn có thể gặp lỗi. Cần một thời điểm hỗ trợ rõ, kênh thông báo, ví dụ API mới và phép kiểm tra ở thời điểm release.

## 13. Lộ trình từng giai đoạn không đánh mất hợp đồng

Một lộ trình khả thi cho ví dụ:

**Giai đoạn 0 — Khảo sát và ghi hợp đồng.** Trước khi sửa, liệt kê public/protected API, constructor, `instanceof`, subclass/override, export, DI và lỗi; viết characterization tests cho lớp thường và subclass. Tách rõ khả năng đang **được hỗ trợ** với việc caller vô tình dùng hành vi không hứa hẹn.

**Giai đoạn 1 — Tách lõi không kế thừa.** Đưa logic xuất bản vào `ReportPublisherCore` nhận capability nhỏ. Không đổi luồng consumer cũ. Test lõi với fake upload; giữ cùng kết quả trên input hợp lệ và lỗi validation.

**Giai đoạn 2 — Bọc tương thích.** Public class cũ (có thể giữ đúng export name) chuyển `publish` vào lõi qua callback **gọi `this.upload` và `this.reportKey`**. Bảo vệ toàn bộ contract lớp con bằng tests và kiểm tra runtime; không chủ động bỏ inherited methods trong giai đoạn này.

**Giai đoạn 3 — Chuyển consumer mới và consumer có thể kiểm soát.** Các ứng dụng được cập nhật sang lõi/API capability; subclass cũ chuyển sang composition/decorator hoặc hook mới. Cập nhật docs, examples, DI, plugin manifests và kiểu public. Nếu có telemetry hợp lệ, theo dõi phạm vi sử dụng API cũ mà không log dữ liệu nhạy cảm.

**Giai đoạn 4 — Kiểm chứng tương thích trong release.** Build thử consumer đại diện, chạy contract tests trên các phiên bản đang hỗ trợ; kiểm tra `instanceof`, dynamic config, loader, import graph và end-to-end hành vi có side effect. Nếu phát hiện consumer ngoài chưa chuyển, phải có quyết định hỗ trợ cụ thể thay vì đoán.

**Giai đoạn 5 — Loại bỏ trong phiên bản phù hợp.** Khi chính sách deprecation cho phép, xóa adapter và inherited API khỏi public contract, đưa consumer còn lại sang capability mới. Ghi breaking change, ví dụ migration, giới hạn ảnh hưởng và rollback/fix-forward theo thực tế.

Không nhất thiết một dự án nhỏ phải đi qua năm release. Đây là **các giai đoạn trách nhiệm**, có thể cùng xảy ra trong một PR nội bộ nếu toàn bộ consumer cùng được kiểm soát. Với SDK có người dùng bên ngoài, các giai đoạn có thể cách nhau theo vòng đời phát hành.

### Tiêu chí chấp nhận ở từng giai đoạn

| Bước | Tiêu chí cụ thể |
| --- | --- |
| Trước chỉnh sửa | Danh mục public/protected, subclass và caller có bằng chứng |
| Lõi mới | Test `publish`/validation/key/upload pass qua fake writer |
| Compatibility adapter | Test inherited methods, `instanceof`, overrides và `super` pass |
| Migration | Consumer mới không phụ thuộc `StorageClient`; consumer cũ còn build/chạy |
| Kiểm tra release | Test contract/DI/serialization theo phạm vi thực tế; docs và thông báo rõ |
| Xóa adapter | Không còn nghĩa vụ support legacy theo policy, có xác nhận phạm vi breaking |

Một PR chỉ đạt test của lõi mới nhưng **không test lớp con cũ** chưa đủ để tuyên bố an toàn cho API có extension points.

## 14. Chọn kỹ thuật refactoring theo trách nhiệm, không theo khẩu hiệu

**Replace Inheritance with Delegation** là một lựa chọn mạnh khi subclass chủ yếu tái sử dụng vài hành động của base nhưng không mang đầy đủ vai trò của base. Nó không phải giải pháp duy nhất:

| Phương án | Phù hợp khi | Nguy cơ cần kiểm chứng |
| --- | --- | --- |
| **Giữ inheritance** | Quan hệ is-a thật, base có hợp đồng ổn định và subtype thay thế được | Fragile base class, override không rõ, hierarchy phình to |
| **Replace Inheritance with Delegation** | Chỉ muốn tái sử dụng một capability, không muốn inherited API | Thay public/protected surface, mất `super`/dispatch |
| **Extract Interface/Capability** | Consumer chỉ cần một hợp đồng nhỏ | Interface không tự bảo vệ runtime và public ABI cũ |
| **Strategy/composition** | Hành vi như upload, định dạng key, audit cần thay độc lập | Quá nhiều lớp/strategy cho hành vi đơn giản |
| **Decorator** | Thêm audit, telemetry, retry quanh một capability | Thứ tự side effect, retry/idempotency và xử lý lỗi |
| **Compatibility adapter** | Cần giữ API/hook cũ khi lõi được tách | Tầng thừa sống mãi nếu không có kế hoạch nghỉ hưu |
| **Pull Up/Push Down Method** | Hierarchy hợp lệ nhưng phương thức đặt sai lớp | Phá hợp đồng base hoặc nhân bản logic |
| **Flatten Hierarchy** | Các lớp kế thừa không có khác biệt thực sự và mọi caller được kiểm soát | Public subclass/constructor/generic assumptions bị phá |

Một đoạn code có thể vừa có **Inappropriate Inheritance** vừa gây **Refused Bequest** (subclass không muốn nhận mọi method base). Nhưng không nên biến mọi phân cấp ít method thành mã xấu. Ví dụ lớp giao diện `AbstractSyntaxTreeNode` có những subtype với các hành vi tổng quát và invariant rõ có thể phù hợp với kế thừa; lợi ích của subtype nằm ở **hợp đồng**, không ở số dòng chia sẻ.

### Composition có thể diễn đạt lại nhu cầu của subclass cũ

`AuditedReportPublisherBefore` kế thừa chỉ để thay `upload` và key. Với API mới, có thể thể hiện hai biến thiên ấy bằng **callback hoặc decorator** thay vì một subclass của publisher:

```ts
function makeAuditedPublisher(
  storage: StorageGateway,
  uploadedKeys: string[]
): ReportPublisherCore {
  return new ReportPublisherCore(
    (key, contents) => {
      // Bảo toàn ngữ nghĩa cũ: ghi nhận lần thử trước khi upload.
      uploadedKeys.push(key);
      storage.upload(key, contents);
    },
    (id) => "audited/reports/" + id + ".txt"
  );
}

const storeForNewClient = new InMemoryStorage();
const loggedKeys: string[] = [];
const auditedCore = makeAuditedPublisher(
  storeForNewClient,
  loggedKeys
);

auditedCore.publish({ id: "weekly", contents: "Sales" });
// loggedKeys = ["audited/reports/weekly.txt"]
```

Đây là cách **migrating subclass behavior to composition**: key factory và hoạt động upload được truyền vào lõi, không phải override base method. Tuy nhiên, nó không giữ `auditedCore instanceof StorageClient` hoặc `auditedCore.remove()`, nên chỉ dùng cho **consumer đã đồng ý API mới**. Với side effect audit có nghĩa “chỉ ghi khi upload thành công”, cần đổi thứ tự và test riêng; không âm thầm sửa chính sách trong lúc migration.

Một hệ thống có nhiều loại audit/định dạng có thể tách callback thành `UploadCapability`, decorator hoặc module policy. Đừng tạo `AbstractAuditedPublisherFactoryStrategy` và hàng loạt subclass chỉ để truyền hai hàm nhỏ khi chưa có bằng chứng độ phức tạp đó mang lại lợi ích.

### Khi nên tiếp tục dùng kế thừa

Giữ inheritance có thể là lựa chọn đúng nếu tất cả subtype thực sự thực hiện **đầy đủ** hợp đồng base; base không phát tán state phụ thuộc vào thứ tự override; pre/postconditions được tài liệu hóa; extension hooks có test chung; và sự thay đổi của base áp dụng đúng cho mọi subtype.

Ví dụ nếu một framework xác định tất cả `DocumentNode` là AST node có `accept(visitor)`, `span` và cùng các invariant cấu trúc, subtype có thể biểu đạt những biến thể thật. Việc loại bỏ hierarchy chỉ để tuân theo câu nói “favor composition over inheritance” có thể phá cơ chế visitor, exhaustiveness hoặc plugin ecosystem mà không giải quyết bất kỳ vấn đề bảo trì đã quan sát nào.

## 15. Các phản mẫu và sai lầm khi “sửa” Inappropriate Inheritance

### 15.1. Chỉ thay `extends` bằng một field chứa base

`class NewPublisher { private storage = new StorageClient(...); }` có thể giảm public API thừa, nhưng nếu mọi method chỉ forwarding lại và API mới vẫn lộ `getStorageClient()` để caller thao tác sâu, ta có thể chuyển từ inheritance misuse thành **Middle Man/Message Chains**. Cần xác định capability nào cần công khai và không trao cả object storage khi chỉ cần xuất bản.

### 15.2. Đổi class trực tiếp trong một patch được quảng cáo “không đổi hành vi”

Việc xóa `upload/remove/exists`, `protected reportKey` và quan hệ `instanceof` là **đổi API** cho consumer cũ. Những thay đổi có thể là mục tiêu tốt ở phiên bản mới, nhưng không nên mô tả là patch refactoring tương đương nếu chưa kiểm chứng phạm vi consumer.

### 15.3. Bỏ qua override bằng cách gọi thẳng collaborator

Trước: `this.upload(key, contents)` gọi override của subclass. Sau: `this.storage.upload(key, contents)` bỏ qua override. Giá trị đầu ra có thể vẫn giống nhưng audit, mã hóa hoặc phân vùng tenant không chạy. Test subclass cần xác minh **số lần và thứ tự gọi**.

### 15.4. Tạo adapter nhưng gọi hook quá sớm

Nếu constructor của adapter gọi `this.reportKey(...)` trước khi subclass khởi tạo field hoặc kết nối, kết quả có thể sai. Thiết kế ở bài chỉ lưu callback rồi gọi khi `publish`, nhưng đây không phải bảo đảm cho mọi code. Khi đổi constructor/lifecycle, phải kiểm chứng trường hợp khởi tạo thực tế.

### 15.5. Chuyển `protected` thành `private` rồi cho là không breaking

`protected` cho phép subclass truy cập trong TypeScript. Chuyển hook sang `private` làm subclass ngoài không compile; đổi sang `#private` còn có khác biệt runtime. Những điểm mở rộng đã tài liệu hóa phải được xử lý như **extension contract** và có migration phù hợp.

### 15.6. Che lỗi TypeScript bằng ép kiểu

`as unknown as StorageClient` không làm `instanceof StorageClient` thành true, không tạo lại prototype chain và không khiến `super.upload` xuất hiện. Nó chỉ làm compiler khó giúp phát hiện lỗi hơn. Nên sửa hợp đồng của caller hoặc cung cấp compatibility layer đúng nghĩa.

### 15.7. Coi mọi method inherited là an toàn để bỏ

Một method của base có thể là entrypoint của plugin, lifecycle hook hoặc điểm gắn annotation. Dù không có call site tĩnh, framework có thể gọi qua reflection/dynamic registry. Cần kiểm tra dependency injection, serialization, public docs và consumer ngoài thay vì kết luận từ “Find References = 0”.

### 15.8. Giữ compatibility adapter mãi mà không theo dõi nhu cầu

Nếu sau nhiều vòng release không còn consumer legacy, lớp adapter tiếp tục kéo `StorageClient` và các capability rủi ro vào API, tạo lại coupling đã định bỏ. Có thể gắn mốc deprecation/review dựa trên version policy và evidence, đồng thời tránh xóa khi chưa đủ căn cứ.

### 15.9. Nhầm type compatibility với tính đúng về quyền

Một publisher mới không có `remove` làm client khó gọi nhầm hơn, nhưng nếu credential storage vẫn cho phép xóa và user có đường gọi khác, không thể coi đây là **kiểm soát quyền**. Authorization và permission ở backend vẫn phải được kiểm tra độc lập.

### 15.10. Chỉ test parent class, không test biến thể thật

Các test của `ReportPublisherBefore` không đảm bảo override của `AuditedReportPublisherBefore` vẫn chạy. Cần kiểm chứng **subclass đại diện**, bao gồm error path, `super` và state của subclass. Với plugin ngoài, có thể cần contract test kit hoặc test tương thích các bản plugin được hỗ trợ.

### 15.11. Đẩy mọi chính sách vào base class

Nếu một base class có hàng loạt nhánh `instanceof`, kiểm tra tên subtype và điều chỉnh policy cho mỗi lớp con, nó trở thành trung tâm biết quá nhiều biến thể. Thay vì thêm hook vô hạn, cân nhắc composition theo chức năng thực sự khác nhau, hoặc một mô hình dữ liệu/strategy có ranh giới rõ.

### 15.12. Gộp refactor hierarchy với thay đổi dữ liệu bền vững

Một hệ thống ORM có inheritance mapping hoặc discriminator column có thể thay schema khi sửa hierarchy. Đừng xóa kế thừa entity rồi tự cho rằng chỉ là thay code: cần xem migration dữ liệu, serialization lịch sử, version API và cách tái tạo subtype. **Ví dụ publisher không có persistence mapping**, nên không giả định logic migration database nào ở đây.

### 15.13. “Xóa được N lớp” là chỉ số thành công duy nhất

Giảm số lớp có thể cải thiện navigability, nhưng nếu mọi consumer phải chuyển sang dùng nhiều đối tượng hạ tầng, hướng phụ thuộc hoặc số nơi sửa một quy tắc có thể xấu đi. Đánh giá qua **hợp đồng được bảo vệ, chi phí bảo trì, test và coupling thật**, không chỉ LOC hay độ sâu cây kế thừa.

### 15.14. Dùng composition nhưng thiết kế API phình ra như base cũ

Nếu `ReportPublisherCore` thêm `upload/remove/exists/list/rename` chỉ để “tương đương” với `StorageClient`, mô hình mới không giải quyết **vấn đề vai trò**. Hãy giữ inherited API trong adapter **cho người dùng cũ**, còn lõi cho người dùng mới chỉ nhận những capability cần thiết.

### 15.15. Quên semantic version và cách thông báo thay đổi

Một thư viện có người dùng bên ngoài cần tài liệu migration, ví dụ subclass mới, mức độ tương thích và kênh thông báo phù hợp. Chỉ đổi export khiến build của client ngoài gãy dù test nội bộ xanh có thể là hồi quy về **quy trình phát hành**, không chỉ về mã nguồn.

## 16. Bài tập tình huống: đánh giá API và lớp con hiện có

### Tình huống A — subclass không dùng nổi method của base

Một `ReadOnlyDocumentStore` kế thừa `DocumentStore` chỉ để dùng `get`, nhưng luôn ném `WRITE_NOT_SUPPORTED` khi client gọi `put`. Trong hợp đồng của `DocumentStore`, mọi store hợp lệ đều phải hỗ trợ ghi.

**Hỏi:** Vì sao đây là bằng chứng mạnh của kế thừa không phù hợp? Có thể thay bằng gì?

Gợi ý: subtype làm yếu hợp đồng base mà client hợp lệ đang dựa vào. Tách capability `ReadableStore` và `WritableStore`, dùng composition để nhận đúng chức năng cần thiết hoặc thiết kế hai interface có ý nghĩa. Nhưng nếu `DocumentStore` là public SDK đang có consumer và plugin, việc thay type phải có migration và test, không chỉ thay tên class.

### Tình huống B — public method kế thừa bị mất

Một consumer đã dùng `publisher.exists(key)` để kiểm tra file sau khi `publish`. Team đổi `ReportPublisher extends StorageClient` thành `ReportPublisherCore`, cùng method `publish`, rồi coi đó là non-breaking.

**Hỏi:** Những hợp đồng nào đã thay?

Gợi ý: `exists` không còn, quan hệ subtype với `StorageClient` cũng mất; các consumer có thể lỗi compile/runtime hoặc thay đổi kết quả `instanceof`. Nếu cần giữ phiên bản cũ, adapter tương thích là một lựa chọn. Về lâu dài, client nên phụ thuộc một capability đọc storage rõ nghĩa thay vì dùng publisher cho việc đó.

### Tình huống C — subclass ghi audit nhưng sau refactor không thấy log

`AuditedReportPublisherBefore` override `upload` để ghi log, sau đó gọi `super.upload`. Sau khi chuyển sang composition, team dùng trực tiếp `storage.upload` từ `publish`. Báo cáo vẫn được ghi đúng file.

**Hỏi:** Vì sao test báo cáo thành công không đủ?

Gợi ý: dynamic dispatch của `this.upload` đã bị bypass; audit hook không chạy. Cần test subclass về log và số lần gọi, hoặc chuyển logic audit sang decorator/callback có contract rõ. Nếu đổi chủ đích sang không audit, phải được duyệt như thay đổi hành vi riêng.

### Tình huống D — `protected` hook biến mất

Một thư viện tài liệu hóa việc override `protected reportKey` để chọn prefix tenant. Version mới xóa hook, dù `publish` còn nhận cùng input.

**Hỏi:** Đây là thay đổi internal hay external?

Gợi ý: với subclass được hỗ trợ, `protected` là extension contract. Xóa nó có thể phá source của plugin và thay nơi ghi; nếu cần giữ tương thích, adapter có thể tiếp tục gọi hook cũ. API mới có thể dùng `ReportKeyFactory` nhưng phải cung cấp hướng dẫn migration, đặc biệt nếu tenant isolation là yêu cầu bảo mật.

### Tình huống E — một plugin gọi `super.publish`

Một subclass override `publish` để ghi metrics rồi gọi `super.publish`. Nhóm viết lại publisher và đổi tên method trong API mới từ `publish` thành `sendReport`.

**Hỏi:** Điều gì phải kiểm chứng ngoài kết quả upload?

Gợi ý: tên method base và đường gọi `super.publish` là một phần hợp đồng extension; xóa method phá code subclass. Nếu muốn API mới, có thể giữ bridge tên cũ ở compatibility class, test metrics trước/sau và công bố migration.

### Tình huống F — hai nhánh `instanceof` trong plugin loader

Plugin loader nhận mọi object `StorageClient` qua `instanceof StorageClient`. Sau khi thay publisher bằng composition, plugin không được nhận nữa. Phía tác giả refactor đề nghị dùng `as StorageClient` để “fix”.

**Hỏi:** Cách sửa có hợp lệ không?

Gợi ý: không. Ép kiểu TypeScript không đổi prototype runtime. Cần định nghĩa **capability mà loader thật sự cần**, dùng explicit registry/token hoặc contract runtime phù hợp; có thể giữ adapter cũ cho plugin chưa chuyển. Kiểm thử loader và registration trong cấu hình thực tế.

### Tình huống G — framework dựa trên hierarchy

Một ORM dùng discriminator để lưu các subtype vào các bảng chung. Team bỏ `extends` vì code smell nhưng không xem migration dữ liệu.

**Hỏi:** Điều gì còn chưa được chứng minh?

Gợi ý: cách ORM nạp subtype cũ, ánh xạ discriminator, dữ liệu lịch sử và serialization có thể đã phụ thuộc hierarchy. Cần kiểm tra cấu hình framework, dữ liệu và integration tests phù hợp. Việc không còn `extends` trong mã không chứng minh đã giữ persistence contract.

### Tình huống H — chỉ một implementation, có cần interface không?

Sau khi bỏ `StorageClient` khỏi publisher, hệ thống chỉ còn một `UploadCapability` implementation nội bộ, không có plugin hay I/O ngoài. Một reviewer muốn giữ thêm factory, strategy và ba lớp chỉ để “dễ mở rộng”.

**Hỏi:** Những yếu tố nào quyết định mức abstraction?

Gợi ý: xem khả năng thay thế có thực, ranh giới dependency, test, vòng đời và chi phí hiểu mã. Một callback hoặc hàm thuần có thể đủ; đừng tạo Speculative Generality chỉ vì tương lai có thể cần provider khác. Nhưng nếu capability đang cách ly vendor hoặc security boundary, interface vẫn có ích ngay cả khi hiện chỉ một implementation.

### Tình huống I — binary compatibility trong thư viện Java

Một SDK Java công khai `class ReportPublisher extends StorageClient`. Tác giả xóa quan hệ kế thừa nhưng giữ method `publish` và biên dịch lại SDK, trong khi plugin của đối tác đã được biên dịch với phiên bản cũ.

**Hỏi:** Có thể kết luận plugin chắc chắn chạy được vì tên method `publish` không đổi không?

Gợi ý: không. Cần đánh giá **binary/ABI compatibility**, virtual dispatch, constructor và class hierarchy với công cụ của Java/JVM, bên cạnh contract tests và kiểm tra source. Đừng lấy kiểm tra TypeScript từ bài này làm chứng cứ tương thích nhị phân cho Java.

### Tình huống J — một adapter tương thích sống quá lâu

Sau ba phiên bản, mọi client do team kiểm soát đã dùng lõi mới. `ReportPublisherCompat` vẫn còn và tiếp tục làm lộ `remove`; người bảo trì muốn xóa ngay.

**Hỏi:** Có thể xác nhận “không còn consumer” chỉ vì tìm reference trong một repository không?

Gợi ý: chưa chắc, nếu package còn client hoặc plugin ngoài. Xem export, version support, thông báo deprecation và bằng chứng sử dụng. Nếu không còn nghĩa vụ tương thích, xóa adapter trong release phù hợp giúp giảm Middle Man; nếu còn, quyết định duy trì phải minh bạch và có mốc xem xét.

### Tình huống K — thay thứ tự audit và upload

Subclass cũ ghi key vào `uploadedKeys` **trước** khi gửi lên storage, kể cả khi storage sau đó lỗi. Trong lõi mới, nhóm chuyển log sang sau upload, nên lỗi storage không còn tạo record audit.

**Hỏi:** Thay đổi này có phải là một phần của Replace Inheritance with Delegation?

Gợi ý: đó là thay đổi **semantics của audit**. Có thể là quyết định tốt nếu yêu cầu audit chỉ ghi thành công, nhưng phải xác định lại contract và test trước khi áp dụng. Đừng gộp thay đổi hành vi với refactor cấu trúc vì khó phân biệt nguyên nhân hồi quy.

### Tình huống L — rủi ro bảo mật không được giải quyết bằng type

Sau khi bỏ `remove` khỏi publisher mới, team tuyên bố “hệ thống giờ không thể xóa báo cáo”. Nhưng credential storage của ứng dụng vẫn có quyền xóa mọi key và endpoint cũ còn nhận request xóa.

**Hỏi:** Những ranh giới nào vẫn cần kiểm chứng?

Gợi ý: quyền ở backend/storage, API authorization, legacy endpoint, audit và phạm vi key. Thiết kế API hẹp giảm khả năng dùng sai từ code bình thường nhưng **không tự ngăn** một đường gọi khác thực hiện hành động nguy hiểm.

## 17. Checklist review trước khi thay inheritance bằng composition

### A. Hiểu hierarchy và hợp đồng

- Kế thừa có biểu đạt quan hệ **is-a** thật, hay chỉ được dùng để tái sử dụng một vài method?
- Có subtype nào phải ném `UNSUPPORTED` cho thao tác base bắt buộc không? Hợp đồng base định nghĩa các giới hạn ấy ra sao?
- Đã xác định invariant, tiền/hậu điều kiện và error contract chung của base chưa?
- Ai sở hữu lý do thay đổi của các method: base, subclass hay một collaborator độc lập?

### B. Kiểm kê bề mặt công khai

- Đã liệt kê toàn bộ **public methods kế thừa**, protected hooks/state, constructor, static members và export name chưa?
- Có consumer nào dùng `super.method`, `instanceof`, generic bound hoặc DI token dựa trên base class không?
- Có subclass ngoài package, plugin, framework hoặc consumer runtime không nằm trong repo không?
- Đã phân biệt **source compatibility**, **runtime/semantic compatibility** và **binary compatibility** theo nền tảng chưa?
- Có kiểm tra reflection, metadata, serialization, ORM và lifecycle nếu hệ thống thật sử dụng chúng không?

### C. Thiết kế API mới

- Component mới có chỉ nhận **capability cần thiết**, thay vì gói cả base class với mọi method không liên quan không?
- Nếu vẫn cần compatibility adapter, nó có giữ đúng tên export, method signature và constructor mà client cũ đã dùng không?
- Lời gọi trong adapter có giữ **dynamic dispatch của override** và những `protected` hook đang hỗ trợ không?
- Có vô tình gọi hook của subclass trước khi nó khởi tạo xong không?
- API mới có làm lộ đường xóa, quyền hoặc dữ liệu không thuộc trách nhiệm publisher không?

### D. Test và bằng chứng

- Đã có characterization tests cho lớp gốc, đầu vào hợp lệ/không hợp lệ, lỗi storage, key và số lần upload chưa?
- Có test subclass hiện có, `super`, audit và thứ tự side effect không?
- Có test hoặc công cụ phân tích dependency/DI để kiểm chứng wiring và runtime identity không?
- Có bảo đảm hợp đồng mới không bắt service import implementation/SDK cụ thể nếu kiến trúc cần một port không?
- Có phân biệt các test **đang giữ legacy** với test **định nghĩa API tương lai** không?

### E. Release và migration

- Đã xác định đây là thay đổi hoàn toàn nội bộ hay **breaking public API** chưa?
- Có bảng consumer và kế hoạch chuyển từng nhóm, đặc biệt các subclass dùng hook hoặc inherited methods không?
- Tài liệu deprecation, ví dụ migration, version policy và thông báo đã đủ theo phạm vi hỗ trợ chưa?
- Đã xác minh không còn consumer cần compatibility adapter trước khi xóa nó chưa?
- Có kế hoạch rollback/fix-forward và đo tác động sau phát hành phù hợp với sản phẩm không?

**Điểm cần nhớ:** Sửa **Inappropriate Inheritance** không dừng ở việc thay `extends` bằng một collaborator. Khi hierarchy đã là public API, **phương thức kế thừa, `protected` hooks, `super`, runtime identity và lớp con hiện có đều có thể là hợp đồng cần đánh giá**. Một giải pháp thận trọng có thể dùng composition cho lõi, giữ adapter tương thích cho consumer cũ và loại bỏ API thừa theo lộ trình đã xác minh. Thành công được đo bằng **ranh giới trách nhiệm rõ hơn và hành vi của consumer được bảo vệ**, không phải chỉ bằng việc lớp mới không còn từ khóa `extends`.
