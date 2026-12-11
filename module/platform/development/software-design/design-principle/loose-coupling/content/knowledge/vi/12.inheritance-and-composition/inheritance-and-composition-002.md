# Nhận diện lớp cơ sở dễ vỡ khi thay đổi triển khai

## Mục tiêu bài học

Kế thừa cho phép lớp con dùng lại trạng thái và hành vi của lớp cơ sở. Cơ chế này có thể hữu ích khi lớp con thực sự là một biến thể có thể thay thế cho lớp cha. Tuy nhiên, kế thừa cũng tạo ra một ranh giới phụ thuộc sâu: lớp con thường phải hiểu giả định, thứ tự xử lý, trạng thái và điểm mở rộng bên trong lớp cơ sở.

Một **lớp cơ sở dễ vỡ (fragile base class)** là lớp cha mà những thay đổi tưởng như nội bộ có thể làm hỏng hành vi của các lớp con, buộc chúng phải sửa hoặc khiến chúng hoạt động sai mà không có thay đổi trực tiếp trong mã lớp con.

Trong thiết kế liên kết lỏng (Loose Coupling), cần nhận diện khi kế thừa đang làm lộ chi tiết triển khai và tạo tác động dây chuyền. Sau bài học, bạn có thể:

- Nhận diện các giả định ngầm mà lớp con phụ thuộc từ lớp cơ sở.
- Phân tích rủi ro khi lớp con kế thừa trạng thái mutable, bất biến và quy tắc xử lý.
- Phát hiện điểm mở rộng `protected`, phương thức override và thứ tự gọi dễ gây vỡ.
- Phân biệt fragile base class với vi phạm Liskov Substitution Principle (LSP).
- Đánh giá khi nào nên giữ kế thừa và khi nào nên chuyển sang composition.
- Lập kế hoạch thay đổi và kiểm thử để giảm tác động đến các lớp con.

## 1. Vì sao lớp cơ sở có thể trở thành điểm dễ vỡ?

Trong kế thừa, lớp con nhận diện và sử dụng các thành viên được kế thừa, có thể ghi đè phương thức và thường dựa vào cách lớp cha tổ chức trạng thái. Điều này tạo ra quan hệ chặt giữa hai phía:

- Lớp cơ sở cung cấp hành vi, trạng thái và các điểm mở rộng.
- Lớp con dựa vào hợp đồng công khai, đôi khi cả chi tiết `protected` hoặc thứ tự xử lý nội bộ.
- Thay đổi trong lớp cơ sở có thể làm thay đổi hành vi mà lớp con quan sát được.

Ví dụ đơn giản:

```typescript
class BaseReport {
  protected rows: string[] = [];

  addRow(row: string): void {
    this.rows.push(row);
  }

  render(): string {
    return this.rows.join("\n");
  }
}

class CsvReport extends BaseReport {
  render(): string {
    return this.rows.map(escapeCsvRow).join("\r\n");
  }
}
```

`CsvReport` dựa vào việc `rows` tồn tại, có kiểu `string[]` và giữ dữ liệu thô theo cách mà `escapeCsvRow` mong đợi. Nếu lớp cơ sở đổi `rows` thành một collection đã chuẩn hóa, lưu theo trang hoặc chỉ cung cấp một iterator có trạng thái, lớp con có thể không còn hoạt động đúng.

Vấn đề là `rows` được xem như chi tiết triển khai của lớp cơ sở nhưng đã trở thành một phần hợp đồng thực tế với lớp con. Đây là dạng phụ thuộc dễ bị bỏ sót khi chỉ xem public API.

## 2. Những dạng phụ thuộc ngầm thường gặp

### 2.1. Lớp con phụ thuộc vào trạng thái kế thừa

Một lớp con có thể đọc hoặc sửa field của lớp cha, đặc biệt khi field được khai báo `protected`:

```typescript
class BaseCart {
  protected items: CartItem[] = [];
  protected subtotal = 0;

  add(item: CartItem): void {
    this.items.push(item);
    this.subtotal += item.price * item.quantity;
  }
}

class PromotionalCart extends BaseCart {
  applyPromotion(rate: number): number {
    return this.subtotal * (1 - rate);
  }
}
```

`PromotionalCart` dựa vào giả định `subtotal` luôn được cập nhật đồng bộ với `items`. Nếu lớp cơ sở đổi cách tính, cập nhật trì hoãn hoặc nạp item từ một nguồn khác mà không cập nhật `subtotal`, quy tắc khuyến mãi sẽ sai.

Rủi ro tăng khi lớp con được phép ghi trực tiếp field. Một lớp con có thể sửa `items` mà không cập nhật `subtotal`, hoặc cập nhật `subtotal` mà không thay đổi `items`. Khi đó, bất biến do lớp cơ sở chịu trách nhiệm bảo vệ đã bị phá vỡ.

### 2.2. Lớp con phụ thuộc vào thứ tự gọi phương thức

Lớp cơ sở có thể gọi các hook mà lớp con ghi đè:

```typescript
abstract class ImportJob {
  async run(): Promise<void> {
    const source = await this.loadSource();
    const parsed = this.parse(source);
    await this.save(parsed);
  }

  protected abstract loadSource(): Promise<string>;
  protected abstract parse(source: string): ParsedData;

  protected async save(data: ParsedData): Promise<void> {
    // Persist data.
  }
}
```

Lớp con phải biết `loadSource()` chạy trước `parse()` và `save()`, đồng thời kết quả mỗi bước được chuyển sang bước kế tiếp. Nếu lớp cơ sở thay đổi thứ tự, gọi `save()` trước một bước xác thực hoặc gọi hook nhiều lần, lớp con có thể bị ảnh hưởng dù chữ ký phương thức không đổi.

Thứ tự xử lý đã trở thành một phần của hợp đồng kế thừa. Nếu hợp đồng này không được công bố và kiểm thử, thay đổi nội bộ rất dễ làm hỏng lớp con.

### 2.3. Lớp con phụ thuộc vào thành viên `protected`

`protected` thường được dùng để cung cấp điểm mở rộng cho lớp con. Nhưng một khi lớp con sử dụng thành viên đó, nó không còn là chi tiết nội bộ có thể thay đổi tự do.

Ví dụ, lớp con có thể:

- đọc field `protected` để tính toán;
- ghi field để thay đổi trạng thái lớp cha;
- gọi một helper với giả định về thời điểm hoặc dữ liệu đầu vào;
- override một phương thức mà lớp cơ sở gọi trong thuật toán của nó.

Thay đổi tên, kiểu, visibility, semantics hoặc thứ tự gọi của thành viên `protected` có thể phá vỡ mọi lớp con phụ thuộc vào nó. Vì vậy, số lượng và phạm vi thành viên `protected` nên được xem như kích thước của hợp đồng mở rộng.

### 2.4. Constructor của lớp cha gọi phương thức có thể override

Đây là một tình huống dễ gây lỗi, đặc biệt trong các ngôn ngữ có virtual dispatch trong constructor:

```typescript
class BasePanel {
  constructor() {
    this.configure();
  }

  protected configure(): void {
    // Default configuration.
  }
}

class SearchPanel extends BasePanel {
  private query = "";

  protected configure(): void {
    console.log(this.query.toLowerCase());
  }
}
```

Trong JavaScript/TypeScript, khi `BasePanel` constructor chạy, phương thức override của `SearchPanel` có thể được gọi trước khi field initializer của lớp con hoàn tất. `this.query` lúc đó chưa được khởi tạo như lớp con kỳ vọng, dẫn đến lỗi.

Một nguyên tắc an toàn là tránh gọi phương thức có thể override từ constructor của lớp cơ sở. Hãy dùng phương thức private/final phù hợp cho khởi tạo nội bộ, hoặc chuyển bước cấu hình thành thao tác rõ ràng sau khi toàn bộ object được tạo.

### 2.5. Lớp con phụ thuộc vào chi tiết thuật toán

Một lớp cơ sở có thể cung cấp Template Method: phương thức điều phối thuật toán tổng thể và gọi các hook để lớp con tùy biến. Mẫu này có ích nếu điểm mở rộng ổn định, nhưng dễ vỡ nếu lớp con phải dựa vào các bước nội bộ không được công bố.

Ví dụ, lớp con override `normalize()` vì lớp cha gọi nó trước khi lưu. Sau này lớp cha chuyển normalization vào một adapter hoặc cache kết quả đã chuẩn hóa, hook không còn được gọi như trước. Chữ ký vẫn tồn tại nhưng semantics đã đổi.

## 3. Ví dụ: lớp cơ sở dễ vỡ khi thay đổi cách lưu trạng thái

Giả sử lớp cơ sở quản lý một danh sách tác vụ:

```typescript
class TaskQueue {
  protected tasks: Task[] = [];

  enqueue(task: Task): void {
    this.tasks.push(task);
  }

  next(): Task | undefined {
    return this.tasks.shift();
  }

  get size(): number {
    return this.tasks.length;
  }
}

class AuditedTaskQueue extends TaskQueue {
  protected audit: string[] = [];

  enqueue(task: Task): void {
    this.audit.push(`queued:${task.id}`);
    super.enqueue(task);
  }

  next(): Task | undefined {
    const task = super.next();
    if (task) this.audit.push(`started:${task.id}`);
    return task;
  }
}
```

`AuditedTaskQueue` phụ thuộc vào các giả định:

- `enqueue()` thêm đúng một tác vụ vào cuối danh sách;
- `next()` lấy và loại bỏ phần tử đầu tiên;
- gọi `super.enqueue()` và `super.next()` thực hiện mutation đồng bộ;
- `tasks` là collection có thể truy cập và thay đổi;
- không có retry, batch hoặc persistence ẩn bên trong các phương thức đó.

Giả sử nhóm phát triển thay `TaskQueue` để lưu tác vụ trong một storage có phân trang:

```typescript
class TaskQueue {
  private readonly store: TaskStore;

  async enqueue(task: Task): Promise<void> {
    await this.store.append(task);
  }

  async next(): Promise<Task | undefined> {
    return this.store.claimNext();
  }
}
```

Lớp cơ sở mới đã đổi phương thức sang bất đồng bộ và đóng gói collection. `AuditedTaskQueue` cũ không còn hợp lệ: nó truy cập `tasks`, gọi `super` như phương thức đồng bộ và ghi audit trước khi biết thao tác lưu có thành công hay không.

Thay đổi triển khai của lớp cha làm lớp con phải sửa. Đây là một dấu hiệu rõ của fragile base class.

### 3.1. Sơ đồ phụ thuộc

```mermaid
flowchart TD
    B[TaskQueue base class]
    S[AuditedTaskQueue subclass]
    B -->|exposes state and methods| S
    S -->|reads/writes protected tasks| B
    S -->|overrides enqueue / next| B
```

Lớp con phụ thuộc vào trạng thái và semantics của lớp cơ sở. Khi những chi tiết đó thay đổi, ranh giới kế thừa truyền thay đổi sang lớp con.

## 4. Dấu hiệu nhận diện lớp cơ sở dễ vỡ

Khi review một cây kế thừa, hãy kiểm tra các dấu hiệu sau:

| Dấu hiệu | Câu hỏi cần đặt ra | Rủi ro |
|---|---|---|
| Nhiều field `protected` | Lớp con có đọc/ghi trực tiếp trạng thái cha không? | Bất biến có thể bị phá từ bên ngoài lớp cơ sở. |
| Nhiều phương thức override | Lớp con có phụ thuộc vào thứ tự gọi hoặc cách gọi `super` không? | Thay đổi thuật toán cha có thể làm hook mất ý nghĩa. |
| Constructor gọi hook override | Phương thức lớp con có chạy trước khi lớp con khởi tạo xong không? | Truy cập trạng thái chưa sẵn sàng. |
| Phương thức cha có side effect ẩn | Lớp con có giả định phương thức chỉ làm một việc không? | Thêm logging, cache, retry hoặc persistence có thể đổi hành vi. |
| Lớp con truy cập nhiều helper nội bộ | Những helper này có được xem như API ổn định không? | Refactor nội bộ phá lớp con. |
| Lớp con gọi `super` theo thứ tự đặc biệt | Bỏ hoặc đổi vị trí gọi `super` có làm mất invariant không? | Hành vi lớp cha không được thực hiện đầy đủ hoặc bị lặp. |
| Constructor cha có nhiều tham số kỹ thuật | Lớp con có phải truyền tiếp config, client hoặc resource không liên quan? | Thay đổi khởi tạo lan qua toàn bộ cây kế thừa. |
| Test lớp con kiểm tra chi tiết lớp cha | Test có phụ thuộc số lần gọi helper hoặc thứ tự hook không? | Refactor nội bộ gây nhiều test failure dù hành vi công khai không đổi. |

Một dấu hiệu riêng lẻ chưa đủ kết luận thiết kế sai. Cần xem mức độ ổn định của hợp đồng, số lớp con, quyền kiểm soát cây kế thừa và khả năng kiểm thử các biến thể.

## 5. Những kiểu thay đổi dễ làm lớp con bị ảnh hưởng

### 5.1. Thay đổi trạng thái hoặc bất biến

Ví dụ, lớp cha từng bảo đảm `balance` luôn không âm. Lớp con override `withdraw()` và sửa field trực tiếp có thể vô tình bỏ qua kiểm tra. Khi lớp cha bổ sung trạng thái `reservedBalance`, lớp con không biết field mới và tiếp tục tính số dư theo quy tắc cũ.

Hãy kiểm tra:

- field nào tạo thành một invariant cùng nhau;
- ai có quyền thay đổi các field đó;
- lớp con có thể tạo trạng thái mà lớp cha không chấp nhận không;
- việc thêm field mới có làm thay đổi ý nghĩa của các phương thức kế thừa không.

### 5.2. Thay đổi thứ tự xử lý

Một lớp cha có thể thay thứ tự validate, normalize, persist hoặc notify. Lớp con override hook dựa vào thứ tự cũ có thể chạy trên dữ liệu chưa hợp lệ hoặc gửi thông báo trước khi thao tác thành công.

### 5.3. Thay đổi kiểu trả về hoặc đồng bộ/bất đồng bộ

Đổi một phương thức từ trả kết quả trực tiếp sang `Promise`, stream hoặc iterator thường ảnh hưởng chữ ký override và cách lớp con phối hợp. Ngay cả khi ngôn ngữ cho phép chuyển đổi, semantics về lỗi, thời điểm hoàn tất và cancellation có thể đã khác.

### 5.4. Thay đổi constructor và dependency

Nếu lớp cha thêm một dependency bắt buộc, mọi lớp con gọi `super(...)` có thể phải thay đổi. Nếu constructor cha tự tạo resource, lớp con có thể khó thay thế hoặc giải phóng resource đúng vòng đời.

### 5.5. Thay đổi semantics của hook

Giữ nguyên tên và kiểu phương thức không có nghĩa hợp đồng vẫn tương thích. Ví dụ `beforeSave()` trước đây chỉ chuẩn hóa dữ liệu, sau này còn ghi audit và gửi event. Lớp con có thể gọi hook nhiều lần hoặc override mà không thực hiện side effect mới.

## 6. Fragile Base Class và Liskov Substitution Principle

Hai khái niệm liên quan nhưng không đồng nhất.

- **Fragile Base Class:** thay đổi trong lớp cơ sở có thể phá các lớp con vì chúng phụ thuộc vào chi tiết hoặc giả định nội bộ của lớp cha.
- **Liskov Substitution Principle (LSP):** một instance của lớp con phải có thể được dùng ở nơi mong đợi lớp cha mà không làm hỏng các bảo đảm hành vi của hợp đồng.

Một cây kế thừa có thể dễ vỡ ngay cả khi các lớp con hiện tại vẫn đáp ứng hành vi công khai của lớp cha. Ngược lại, một lớp con có thể vi phạm LSP do thay đổi tiền điều kiện, hậu điều kiện hoặc invariant, dù lớp cơ sở ít thay đổi.

Ví dụ: lớp cha cho phép `save()` với mọi trạng thái hợp lệ, nhưng lớp con chỉ cho phép lưu khi một cờ nội bộ đã bật mà không thể hiện điều kiện đó trong hợp đồng. Consumer dùng lớp con thay cho lớp cha có thể gặp lỗi bất ngờ.

Khi đánh giá kế thừa, cần kiểm tra cả:

1. **Độ bền trước thay đổi:** lớp con có phụ thuộc vào chi tiết triển khai của lớp cha không?
2. **Khả năng thay thế:** lớp con có giữ đúng hành vi và bảo đảm của hợp đồng lớp cha không?

## 7. Quy trình phân tích một cây kế thừa

### Bước 1: Xác định lớp cơ sở và tất cả lớp con

Lập danh sách lớp kế thừa trực tiếp và gián tiếp. Đừng chỉ dừng ở lớp con gần nhất vì một lớp cháu có thể override hoặc truy cập thành viên từ nhiều tầng phía trên.

### Bước 2: Lập bản đồ trạng thái kế thừa

Ghi các field public/protected, trạng thái mutable, collection và invariant liên quan. Đánh dấu lớp con nào đọc hoặc ghi từng field.

### Bước 3: Lập bản đồ điểm override

Tìm tất cả phương thức được override và nơi gọi `super`. Với mỗi hook, ghi:

- ai gọi hook và trong điều kiện nào;
- thứ tự gọi so với các bước khác;
- dữ liệu đầu vào và trạng thái mà hook có thể quan sát;
- side effect mà lớp con được phép thực hiện;
- có thể gọi nhiều lần hoặc gọi bất đồng bộ không.

### Bước 4: Xác định giả định ngầm

Đọc mã lớp con và ghi lại những điều nó giả định về lớp cha: kiểu collection, giá trị mặc định, thứ tự xử lý, đồng bộ, trạng thái trước/sau mỗi phương thức và cách `super` hoạt động.

### Bước 5: Mô phỏng thay đổi triển khai

Chọn một thay đổi thực tế, chẳng hạn chuyển lưu trữ trong bộ nhớ sang database, thêm cache, đổi xử lý đồng bộ sang bất đồng bộ hoặc bổ sung một invariant. Dự đoán lớp con nào cần sửa và vì sao.

### Bước 6: Đánh giá hợp đồng và kiểm thử

Kiểm tra xem các giả định của lớp con có được mô tả trong API/tài liệu và có test bảo vệ không. Nếu chỉ có test nội bộ lớp cha mà không có test hành vi cho từng lớp con, rủi ro có thể bị bỏ sót.

### Bước 7: Chọn giữ kế thừa hay chuyển sang composition

Nếu các lớp con thực sự là subtype ổn định và extension point được kiểm soát, có thể giữ kế thừa. Nếu chúng chỉ kế thừa để dùng lại code hoặc phải biết nhiều chi tiết cha, hãy cân nhắc tách hành vi thành collaborator và inject vào lớp cần dùng.

## 8. Ví dụ cải tiến: từ kế thừa trạng thái sang composition

Trong ví dụ `TaskQueue`, lớp con chỉ cần ghi audit khi tác vụ được thêm hoặc lấy ra. Nó không nhất thiết phải kế thừa toàn bộ trạng thái queue.

### 8.1. Dùng collaborator cho audit

```typescript
interface TaskStore {
  append(task: Task): Promise<void>;
  claimNext(): Promise<Task | undefined>;
  count(): Promise<number>;
}

interface TaskAudit {
  record(event: TaskQueueEvent): Promise<void>;
}

class TaskQueue {
  constructor(
    private readonly store: TaskStore,
    private readonly audit: TaskAudit,
  ) {}

  async enqueue(task: Task): Promise<void> {
    await this.store.append(task);
    await this.audit.record({ type: "queued", taskId: task.id });
  }

  async next(): Promise<Task | undefined> {
    const task = await this.store.claimNext();
    if (task) {
      await this.audit.record({ type: "started", taskId: task.id });
    }
    return task;
  }

  size(): Promise<number> {
    return this.store.count();
  }
}
```

Giờ `TaskQueue` cộng tác với `TaskStore` và `TaskAudit` qua hợp đồng. Có thể thay storage hoặc audit adapter mà không cần tạo subclass truy cập trạng thái queue.

Nếu muốn tắt audit, có thể inject `NoOpTaskAudit`. Nếu muốn lưu audit vào database hoặc phát event, chỉ cần adapter khác triển khai `TaskAudit`.

### 8.2. Sơ đồ composition

```mermaid
flowchart TB
    Q[TaskQueue] --> S[TaskStore port]
    Q --> A[TaskAudit port]
    M[DatabaseTaskStore] --> S
    L[LogTaskAudit] --> A
```

Hành vi queue, lưu trữ và audit có trách nhiệm riêng. Thay đổi cách lưu trữ không buộc lớp audit hoặc lớp điều phối phải hiểu cấu trúc nội bộ của nhau.

### 8.3. Khi nào composition tốt hơn?

Composition thường phù hợp khi:

- lớp con chỉ muốn tái sử dụng một phần hành vi của lớp cha;
- lớp con phải truy cập nhiều field `protected`;
- thay đổi ở lớp cha thường kéo theo nhiều lớp con;
- các biến thể cần kết hợp nhiều chính sách độc lập;
- hành vi cần thay đổi theo cấu hình hoặc môi trường lúc chạy;
- các lớp con không thực sự có quan hệ “is-a” ổn định.

Composition cũng có chi phí: cần thiết kế collaborator, truyền dependency và điều phối giao tiếp. Không nên tách mọi phương thức thành một object riêng nếu nó không tạo ra ranh giới có ý nghĩa.

## 9. Khi nào kế thừa vẫn là lựa chọn phù hợp?

Kế thừa có thể hợp lý khi:

- lớp con thực sự là một dạng của lớp cha và có thể thay thế lớp cha theo hợp đồng;
- hành vi chung ổn định và có ý nghĩa ở cấp abstraction;
- lớp cơ sở công bố rõ các extension point được hỗ trợ;
- trạng thái được đóng gói, lớp con không cần sửa trực tiếp invariant nội bộ;
- số lớp con và phạm vi thay đổi có thể kiểm soát;
- test xác nhận hợp đồng chung cho mọi subtype.

Ví dụ, một interface `Shape` với phương thức `area()` có thể là abstraction ổn định nếu mọi implementation tuân theo cùng semantics. Tuy nhiên, nếu lớp cha chứa state và thuật toán phức tạp mà mọi lớp con phải override nhiều hook, rủi ro fragile base class cao hơn.

Một lớp cơ sở tốt nên:

- giữ field ở private khi lớp con không cần truy cập trực tiếp;
- cung cấp phương thức có ý nghĩa thay vì mở toàn bộ trạng thái;
- hạn chế số hook và ghi rõ thứ tự/điều kiện gọi;
- tránh gọi phương thức override trong constructor;
- không để lớp con phải duy trì invariant của lớp cha;
- giữ hành vi công khai và semantics ổn định giữa các phiên bản.

## 10. Kiểm thử để phát hiện lớp cơ sở dễ vỡ

### 10.1. Contract test cho lớp cơ sở và mọi subtype

Nếu nhiều implementation kế thừa cùng một hợp đồng, có thể dùng một bộ kiểm thử chung để xác nhận hành vi mà consumer được phép dựa vào:

```typescript
function taskQueueContract(createQueue: () => TaskQueuePort) {
  describe("TaskQueue contract", () => {
    it("returns an enqueued task once", async () => {
      const queue = createQueue();
      const task = makeTask("T-1");

      await queue.enqueue(task);
      expect(await queue.next()).toEqual(task);
      expect(await queue.next()).toBeUndefined();
    });
  });
}
```

Chạy cùng contract test cho từng implementation giúp phát hiện khác biệt hành vi. Với inheritance, test nên tập trung vào hợp đồng mà lớp con phải giữ, không chỉ kiểm tra các helper protected.

### 10.2. Test thay đổi lớp cơ sở

Trước khi sửa lớp cha, xác định các lớp con bị ảnh hưởng và thêm test cho các giả định quan trọng. Sau thay đổi, chạy test của cả cây kế thừa, không chỉ test lớp cha.

Các tình huống cần thử:

- thêm field hoặc thay đổi cách lưu state;
- thay thứ tự gọi hook;
- chuyển phương thức sang async;
- thêm validation hoặc side effect;
- thay đổi constructor và dependency;
- gọi phương thức override trong giai đoạn khởi tạo.

### 10.3. Kiểm thử bất biến

Nếu lớp cha quản lý invariant như `available >= 0`, mọi thao tác public và extension point cần bảo đảm invariant sau khi hoàn tất. Test nên kiểm tra invariant qua API công khai sau các thao tác của cả lớp cha và lớp con.

### 10.4. Architecture test và review cây kế thừa

Architecture test có thể phát hiện module phụ thuộc sai package hoặc vòng phụ thuộc, nhưng thường không đủ để chứng minh một lớp cơ sở có hợp đồng mở rộng an toàn. Cần kết hợp phân tích override, quyền truy cập protected và test hành vi.

## 11. Những nhầm lẫn cần tránh

- **Cho rằng protected là an toàn vì không public:** protected vẫn là hợp đồng đối với mọi lớp con và có thể được sử dụng rộng rãi.
- **Cho rằng đổi private/protected chỉ là refactor nội bộ:** nếu lớp con đang truy cập protected, thay đổi đó ảnh hưởng source compatibility.
- **Cho rằng thêm một phương thức vào lớp cha luôn an toàn:** phương thức mới có thể gọi hook override hoặc làm đổi thứ tự/side effect.
- **Gọi phương thức có thể override trong constructor:** lớp con có thể chưa khởi tạo field của nó khi hook chạy.
- **Dựa vào `super` như một lời gọi không có side effect:** lớp cha có thể đổi logic, thứ tự hoặc semantics của phương thức.
- **Dùng inheritance chỉ để tránh lặp code:** composition có thể tái sử dụng hành vi mà không kế thừa trạng thái và giả định.
- **Nhầm fragile base class với LSP:** một khái niệm nói về độ nhạy của lớp con trước thay đổi lớp cha; khái niệm kia nói về khả năng thay thế theo hợp đồng.
- **Chuyển tất cả sang composition một cách máy móc:** composition cũng cần ranh giới hợp lý, không nên tạo quá nhiều collaborator nhỏ không có trách nhiệm rõ.
- **Chỉ chạy test của lớp cha:** lớp con có thể có giả định riêng mà test lớp cha không bao phủ.

## 12. Checklist đánh giá lớp cơ sở

- [ ] Tôi đã liệt kê tất cả lớp con trực tiếp và gián tiếp chưa?
- [ ] Lớp con có đọc hoặc ghi field `protected` của lớp cha không?
- [ ] Có invariant nào được tạo bởi nhiều field kế thừa không?
- [ ] Lớp con có override phương thức hoặc phụ thuộc vào thứ tự gọi hook không?
- [ ] Lớp cơ sở có gọi phương thức có thể override trong constructor không?
- [ ] Phương thức lớp cha có side effect hoặc semantics không được công bố không?
- [ ] Thay đổi kiểu dữ liệu, async behavior hoặc constructor có lan sang lớp con không?
- [ ] Có thể kiểm tra hành vi lớp con qua một hợp đồng công khai ổn định không?
- [ ] Lớp con có thực sự là subtype có thể thay thế cho lớp cha không?
- [ ] Composition hoặc strategy có thể cô lập phần hành vi biến động tốt hơn không?
- [ ] Test bao phủ invariant, hook, thứ tự xử lý và toàn bộ subtype liên quan chưa?

Lớp cơ sở dễ vỡ thường xuất hiện khi lớp con biết quá nhiều về trạng thái và cách lớp cha thực hiện công việc. Hãy kiểm tra field kế thừa, hook override, thứ tự gọi và invariant trước khi thay đổi lớp cha. Khi lớp con chỉ cần một phần hành vi, chuyển phần đó thành collaborator và dùng composition thường giúp giới hạn tác động thay đổi, trong khi vẫn giữ hợp đồng cộng tác rõ ràng.
