# Phát hiện đối tượng phải được gọi theo thứ tự ngầm mới hoạt động đúng

> **Chương:** API và luồng xử lý  
> **Module:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL` — học nhận diện code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn kỹ thuật refactoring phù hợp thay vì sửa máy móc.

Một object có thể cung cấp nhiều method riêng lẻ trông rất đơn giản: `configure()`, `open()`, `write()`, `finish()`. Nhưng nếu chỉ gọi đúng thứ tự `configure → open → write* → finish` mới chạy được, còn gọi sai thứ tự sẽ ném lỗi, làm mất dữ liệu hoặc để lại tài nguyên chưa đóng, thì **hợp đồng thực của object nằm trong chuỗi gọi** chứ không chỉ trong từng method.

Đây là dạng **Temporal Coupling** (phụ thuộc theo thời gian/thứ tự gọi): một thao tác chỉ hợp lệ sau thao tác khác, hoặc một số thao tác phải diễn ra trước/sau nhau để object hoạt động đúng. Nếu thứ tự ấy chỉ tồn tại trong trí nhớ người dùng API, comment rời rạc hoặc một ví dụ trong README, caller rất dễ sử dụng sai.

Ví dụ, một exporter bắt buộc phải được cấu hình trước khi mở file; phải mở trước khi ghi; phải ghi xong mới đóng. Caller có thể gọi `writeRow()` trước `open()`, quên `finish()` trên một nhánh lỗi, hoặc gọi `finish()` hai lần. Test happy path vẫn xanh, trong khi một nhánh lỗi production để lại file dở dang.

Bài học này tập trung vào **phát hiện thứ tự ngầm và đưa nó thành hợp đồng rõ ràng**. Các hướng xử lý gồm:

- Thiết kế API theo giai đoạn (*typestate*) để chỉ cung cấp thao tác hợp lệ ở từng trạng thái.
- Dùng một hàm/use case điều phối toàn bộ lifecycle khi caller không cần kiểm soát từng bước.
- Mô hình hóa state machine tường minh khi đối tượng có vòng đời dài hoặc nhiều transition.
- Bảo vệ transition ở runtime, đặc biệt với async, lỗi I/O và tham chiếu object cũ.
- Test thứ tự thành công, gọi sai thứ tự, gọi lặp, lỗi giữa chừng và thao tác đồng thời.

Không phải mọi thứ tự gọi đều là code smell. Một giao thức như transaction `begin → commit/rollback` hoặc stream `open → read → close` vốn có vòng đời. Smell xuất hiện khi **trình tự quan trọng nhưng API không biểu đạt, không kiểm tra hoặc không bảo vệ nó**, khiến caller phải tự ghi nhớ các bước và mọi đường lỗi.

Sau bài học, bạn có thể:

- Nhận diện Temporal Coupling trong API nhiều bước, lifecycle, builder, resource và workflow.
- Phân biệt thứ tự nghiệp vụ có chủ đích với thứ tự gọi ngầm do thiết kế API kém.
- Tìm các dấu hiệu như `not initialized`, cờ boolean, method chỉ hợp lệ sau `open` hoặc `authenticate`.
- Thiết kế API theo trạng thái để ngăn một số lời gọi sai giai đoạn ở compile time.
- Dùng state machine tường minh cho lifecycle phức tạp và kiểm tra transition ở runtime.
- Bảo đảm cleanup, close, abort, retry và idempotency khi thao tác async thất bại.
- Viết test cho chuỗi gọi hợp lệ, transition không hợp lệ, lỗi giữa chừng và concurrent calls.
- Chọn giữa typestate, orchestrator, builder, state machine hoặc API một bước dựa trên nhu cầu thực tế.
- Đánh giá cải thiện qua số trạng thái ẩn, lỗi thứ tự gọi và độ rõ của contract, không chỉ số method.

## 1. Temporal Coupling là gì?

Temporal Coupling xuất hiện khi **tính hợp lệ của một lời gọi phụ thuộc vào những lời gọi đã xảy ra trước đó hoặc sẽ xảy ra sau đó**.

```ts
const exporter = new CsvExporter();

exporter.setColumns(["id", "email"]);
await exporter.open("customers.csv");
await exporter.writeRow({ id: "C-1", email: "a@example.test" });
await exporter.finish();
```

Chuỗi này có thể đúng, nhưng API để caller tự nhớ nhiều điều:

- Có được gọi `open()` trước `setColumns()` không?
- Có thể gọi `writeRow()` nhiều lần không?
- Có thể gọi `finish()` trước khi ghi dòng nào không?
- Sau `finish()`, có được ghi thêm không?
- Nếu `writeRow()` lỗi, phải gọi `finish()` hay `abort()`?
- Nếu `open()` lỗi một phần, tài nguyên đã được giải phóng chưa?
- Có được gọi hai `writeRow()` cùng lúc không?

Nếu câu trả lời chỉ nằm trong implementation, caller phải biết **một giao thức ẩn**.

### 1.1. Thứ tự gọi không phải lúc nào cũng xấu

| Trường hợp | Có cần thứ tự? | Đánh giá |
| --- | --- | --- |
| `builder.setName().setAddress().build()` | Có | Hợp lệ nếu builder kiểm tra dữ liệu bắt buộc |
| `transaction.begin() → commit()/rollback()` | Có | Vòng đời giao dịch cần được bảo vệ |
| `socket.connect() → send() → close()` | Có | Lifecycle tài nguyên là bản chất API |
| `client.initialize()` phải gọi thủ công trước mọi method khác | Có | Ứng viên Temporal Coupling nếu trạng thái bị ẩn |
| `setMode()` phải gọi trước `start()` nhưng caller không được hướng dẫn | Có | Hợp đồng chưa rõ |
| `writeRow()` chỉ hoạt động sau `open()`, gọi sai gây lỗi muộn | Có | API có thể biểu đạt trạng thái tốt hơn |
| `foo()` rồi `bar()` theo yêu cầu nghiệp vụ | Có | Có thể là workflow có chủ đích; cần orchestration rõ |

Một giao thức có thứ tự **không tự động là smell**. Vấn đề là liệu API có cho người gọi biết và tuân thủ giao thức ấy một cách an toàn hay không.

### 1.2. Phân biệt Temporal Coupling với State

Một object có state không đồng nghĩa với thiết kế xấu. `Order` có thể chuyển từ `DRAFT` sang `SUBMITTED` rồi `PAID`; trạng thái là một phần mô hình nghiệp vụ.

Temporal Coupling đáng lo khi:

- State cần thiết không thể quan sát hoặc không được mô tả trong contract.
- Method public có thể được gọi ở bất kỳ lúc nào dù chỉ hợp lệ trong một giai đoạn.
- Caller phải nhớ một chuỗi method cụ thể.
- Mỗi caller tự lặp chuỗi đó và dễ bỏ sót cleanup.
- Lỗi chỉ xuất hiện ở một bước sau, khó truy ngược lời gọi đã tạo trạng thái sai.
- Có các cờ như `initialized`, `opened`, `configured` nhưng không có state machine rõ ràng.

**State là dữ liệu của đối tượng; temporal coupling là sự phụ thuộc giữa các thao tác theo trình tự.** Có thể mô hình hóa state tốt để làm trình tự rõ và kiểm soát được.

## 2. Dấu hiệu trong code và lỗi vận hành

Một số mẫu code gợi ý API đang dựa vào thứ tự ngầm.

### 2.1. Method kiểm tra cờ initialized

```ts
class ReportClient {
  private initialized = false;

  initialize(): void {
    this.initialized = true;
  }

  fetchReport(): void {
    if (!this.initialized) {
      throw new Error("Client is not initialized");
    }
    // ...
  }
}
```

Caller phải nhớ gọi `initialize()`. Nếu quên, lỗi xuất hiện ở một method khác và có thể chỉ xảy ra ở một nhánh triển khai. Cần hỏi liệu khởi tạo có thể chuyển vào constructor/factory hoặc composition root không.

### 2.2. Method phụ thuộc vào thứ tự cấu hình

```ts
class CsvExporter {
  private columns?: string[];
  private opened = false;

  setColumns(columns: string[]): void {
    this.columns = columns;
  }

  open(): void {
    if (!this.columns) throw new Error("Columns are required");
    this.opened = true;
  }

  writeRow(row: Record<string, string>): void {
    if (!this.opened) throw new Error("Exporter is not open");
    // ...
  }
}
```

API có ít nhất hai trạng thái: chưa mở và đã mở. Nhưng trạng thái cấu hình và vòng đời được thể hiện bằng các field optional/boolean riêng lẻ, khiến số tổ hợp có thể tăng. Ví dụ `columns` có thể chưa có nhưng `opened` lại true nếu code bị lỗi; trạng thái đó không hợp lệ nhưng kiểu dữ liệu vẫn biểu diễn được.

### 2.3. Cleanup chỉ nằm ở happy path

```ts
const client = new DatabaseClient();
await client.connect();

const rows = await client.query("SELECT ...");
await client.close();
return rows;
```

Nếu `query` ném lỗi, `close()` có thể không được gọi. Đây không chỉ là thứ tự gọi mà còn là **quản lý tài nguyên và exception safety**. Cần `try/finally`, resource scope hoặc API tự quản lý lifecycle.

### 2.4. Các dấu hiệu khác

- Comment “phải gọi A trước B” ở nhiều caller.
- Một method public chỉ hợp lệ sau một callback.
- Test setup lặp lại cùng chuỗi method trước khi test hành vi.
- Một object dùng nhiều boolean như `isOpen`, `isConfigured`, `isCommitted`.
- Một method đổi nghĩa tùy việc method khác đã được gọi hay chưa.
- Caller phải gọi `reset()` trước khi tái sử dụng object.
- Các lỗi `not connected`, `already started`, `already disposed` xuất hiện rải rác.
- Có race khi hai thao tác async chạy song song trên cùng object.
- Cleanup bị gọi hai lần tạo lỗi hoặc giải phóng tài nguyên hai lần.

Không phải cứ có `initialize()` hoặc `close()` là sai. Cần xem **vòng đời có được đóng gói và contract có đủ rõ không**.

## 3. Ca nghiên cứu: CSV exporter có thứ tự gọi ngầm

Giả sử ứng dụng cần xuất danh sách khách hàng thành CSV. Một file có header và các dòng dữ liệu. Sink ghi file là I/O bất đồng bộ.

### 3.1. Hợp đồng của ví dụ

- Exporter nhận danh sách cột trước khi bắt đầu.
- Cột hợp lệ là `id` và `email`; phải có ít nhất một cột, không được lặp.
- Khi bắt đầu, exporter mở sink và ghi header.
- Mỗi dòng chỉ được ghi sau khi header đã ghi thành công.
- Gọi `finish()` đóng sink và trả số dòng đã ghi thành công.
- Ghi sau khi finish hoặc finish hai lần là không hợp lệ.
- Nếu mở/ghi/đóng lỗi, exporter chuyển sang trạng thái lỗi và cố gắng abort tài nguyên.
- Mỗi thao tác ghi phải được await tuần tự; không cho phép hai write/finish chạy chồng lên nhau.
- `abort()` an toàn khi gọi sau một lần open chưa hoàn tất hoặc sau thao tác lỗi; adapter cụ thể phải bảo đảm contract này.

Các giả định về sink được công bố để test có nghĩa. Adapter file thực cần kiểm tra hành vi khi process bị kill, disk full, quyền truy cập bị thu hồi hoặc close thất bại.

### 3.2. Kiểu dữ liệu

```ts
type CsvColumn = "id" | "email";

type CsvRow = Readonly<{
  id: string;
  email: string;
}>;

type ExportReceipt = Readonly<{
  path: string;
  rowsWritten: number;
}>;

interface CsvSink {
  open(path: string): Promise<void>;
  writeLine(line: string): Promise<void>;
  close(): Promise<void>;
  abort(): Promise<void>;
}
```

`CsvSink` là port để tập trung vào giao thức exporter. Nó không đại diện API của một filesystem cụ thể. Adapter file, object storage hoặc test fake có thể triển khai cùng contract.

## 4. Trước refactoring: một object có nhiều method và trạng thái ẩn

### 4.1. API cũ

```ts
class CsvExporterBefore {
  private columns?: CsvColumn[];
  private opened = false;
  private finished = false;
  private rowsWritten = 0;

  constructor(private readonly sink: CsvSink) {}

  configure(columns: CsvColumn[]): void {
    if (this.opened) {
      throw new Error("Cannot configure after open");
    }
    if (columns.length === 0) {
      throw new Error("At least one column is required");
    }
    this.columns = [...columns];
  }

  async open(path: string): Promise<void> {
    if (!this.columns) {
      throw new Error("Configure columns first");
    }
    if (this.opened) {
      throw new Error("Exporter already opened");
    }

    await this.sink.open(path);
    await this.sink.writeLine(this.columns.join(","));
    this.opened = true;
  }

  async writeRow(row: CsvRow): Promise<void> {
    if (!this.opened || this.finished || !this.columns) {
      throw new Error("Exporter is not writable");
    }

    const line = this.columns
      .map(column => encodeCsvCell(row[column]))
      .join(",");

    await this.sink.writeLine(line);
    this.rowsWritten += 1;
  }

  async finish(): Promise<ExportReceipt> {
    if (!this.opened || this.finished) {
      throw new Error("Exporter cannot be finished");
    }

    await this.sink.close();
    this.finished = true;

    return {
      path: "unknown",
      rowsWritten: this.rowsWritten
    };
  }
}

function encodeCsvCell(value: string): string {
  return '"' + value.replaceAll('"', '""') + '"';
}
```

Đây là ví dụ minh họa các trạng thái ẩn; một số vấn đề cần nhận diện:

1. Caller phải biết `configure → open → writeRow* → finish`.
2. `columns` optional, `opened` và `finished` là các biến độc lập; class cho phép nhiều tổ hợp trạng thái.
3. `finish()` trả path giả `"unknown"` vì path không được lưu đúng nơi; contract thiếu dữ liệu cần thiết.
4. Nếu `sink.open()` thành công nhưng ghi header lỗi, `opened` vẫn false và không có abort; tài nguyên có thể bị bỏ lại.
5. Nếu `writeLine()` lỗi, trạng thái không chuyển thành failed và caller có thể tiếp tục dùng object ở trạng thái không xác định.
6. Hai `writeRow()` async có thể chạy đồng thời; thứ tự ghi tùy adapter.
7. Sau `finish()`, method bị chặn bằng runtime checks, nhưng compiler vẫn cho phép caller gọi.
8. Không có API `abort()` rõ cho caller và không có chính sách cleanup thống nhất.

Thiết kế có thể hoạt động trong happy path, nhưng **caller phải hiểu giao thức và implementation phải tự bảo vệ nhiều transition**.

### 4.2. Caller cũ

```ts
const exporter = new CsvExporterBefore(sink);

exporter.configure(["id", "email"]);
await exporter.open("customers.csv");
await exporter.writeRow({
  id: "C-001",
  email: "a@example.test"
});
const receipt = await exporter.finish();
```

Nếu caller quên `configure`, lỗi chỉ xuất hiện khi `open` được gọi. Nếu caller trả về sớm sau lỗi ghi, nó có thể quên cleanup. Nếu một hàm khác giữ reference tới exporter và gọi `finish`, caller đầu có thể không còn biết object đang ở trạng thái nào.

### 4.3. Ma trận trạng thái và lời gọi

| Trạng thái hiện tại | `configure` | `open` | `writeRow` | `finish` |
| --- | --- | --- | --- | --- |
| Chưa cấu hình | Cho phép | Lỗi | Lỗi | Lỗi |
| Đã cấu hình | Cho phép trước open | Cho phép | Lỗi | Lỗi |
| Đang ghi | Lỗi | Lỗi | Cho phép tuần tự | Cho phép |
| Đã hoàn tất | Lỗi | Lỗi | Lỗi | Lỗi |
| Đã lỗi | Không xác định trong API cũ | Không xác định | Có thể gọi lại sai | Có thể lỗi thêm |

Bảng này cho thấy giao thức đã tồn tại dù API không làm nó nổi bật. Nếu caller có thể nhìn thấy một object ở mọi giai đoạn, mọi method cần kiểm tra state và các caller phải biết khi nào được gọi.

## 5. Cách phát hiện thứ tự ngầm trong dự án

### 5.1. Tìm dấu vết trong code

Tìm các từ khóa và mẫu sau:

- `initialize`, `configure`, `connect`, `open`, `start`.
- `finish`, `commit`, `close`, `dispose`, `shutdown`.
- Field boolean `initialized`, `configured`, `opened`, `committed`.
- Lỗi `not initialized`, `must be opened`, `already closed`.
- Comment chứa “before”, “after”, “must call”, “only after”.
- Constructor tạo object chưa dùng được cho tới khi gọi method setup.
- Test setup lặp đi lặp lại cùng một chuỗi method.

Ví dụ lệnh tìm kiếm trong repository (Bash):

```bash
rg -n "initialize|configure|connect|open|finish|commit|close|dispose" src/
rg -n "not initialized|must be opened|already closed|call .* first" src/
rg -n "isInitialized|isConfigured|isOpen|isCommitted" src/
```

Trong PowerShell, có thể chạy `rg` cùng các pattern tương tự. Đừng search toàn bộ dependency/vendor/generated output nếu nó làm nhiễu kết quả.

### 5.2. Đọc caller, không chỉ implementation

Một class có state machine tốt bên trong vẫn có thể có API gây khó hiểu. Hãy tìm mọi caller:

- Caller nào gọi setup?
- Có caller nào quên setup hoặc gọi setup hai lần?
- Có caller nào gọi method theo thứ tự khác?
- Có nhánh exception/return sớm nào bỏ cleanup?
- Có object nào được chia sẻ giữa nhiều request/task?
- Có async operation nào chạy song song trên cùng instance?
- Có test nào chỉ pass khi chạy theo một thứ tự suite nhất định?

Caller là nơi cho thấy **giao thức có được lặp và ghi nhớ thủ công hay không**.

### 5.3. Dùng Git history để tìm bug theo thứ tự

```bash
git log --oneline --all --grep="not initialized"
git log -G "already open|already closed|must call|not writable" -- src/
git blame -L 20,90 -- src/export/csv-exporter.ts
```

History có thể chỉ ra bugfix thêm guard, thêm flag hoặc đổi thứ tự gọi. Nhưng không kết luận chỉ từ tên commit; đọc diff, test và issue để biết **thứ tự là contract hay workaround cho bug khác**.

### 5.4. Tín hiệu từ test và production

- Test chạy riêng thì xanh nhưng chạy cùng suite lại lỗi do shared instance.
- Production log có lỗi “not connected” hoặc “already finished”.
- Resource leak tăng sau một nhánh exception.
- Hai request dùng chung singleton và thao tác trên cùng lifecycle object.
- Thứ tự event thay đổi khi thêm await hoặc retry.
- API có nhiều comment hướng dẫn cách gọi nhưng không có runtime/type guard.

Những tín hiệu này giúp khoanh vùng; vẫn phải xác định **state transition hợp lệ và owner của lifecycle** trước khi refactor.

## 6. Thiết kế API theo giai đoạn (Typestate)

Một cách giảm Temporal Coupling là **biểu diễn từng giai đoạn bằng một kiểu khác nhau**. Caller chỉ nhận object của giai đoạn tiếp theo sau khi bước trước hoàn tất.

Ví dụ:

- Cấu hình cột tạo ra `ConfiguredCsvExport`.
- Bắt đầu export tạo ra `WritingCsvExport`.
- Ghi xong và đóng trả `ExportReceipt`.
- Giai đoạn đang ghi mới có `writeRow` và `finish`.

Đây là ý tưởng **typestate**: trạng thái object được thể hiện trong type/API, giúp compiler ngăn một số lời gọi sai giai đoạn.

### 6.1. Contract theo giai đoạn

```ts
interface ConfiguredCsvExport {
  start(sink: CsvSink, path: string): Promise<WritingCsvExport>;
}

interface WritingCsvExport {
  writeRow(row: CsvRow): Promise<void>;
  finish(): Promise<ExportReceipt>;
  abort(): Promise<void>;
}

function configureCsvExport(
  columns: ReadonlyArray<CsvColumn>
): ConfiguredCsvExport {
  // Implementation ở phần tiếp theo.
  throw new Error("Implementation follows");
}
```

Caller không thể gọi `writeRow` trên `ConfiguredCsvExport` vì method ấy không có trong interface. Muốn ghi, caller phải chờ `start()` trả về `WritingCsvExport`.

### 6.2. Cài đặt API typestate

```ts
function configureCsvExport(
  columns: ReadonlyArray<CsvColumn>
): ConfiguredCsvExport {
  if (columns.length === 0) {
    throw new Error("At least one column is required");
  }

  const allowedColumns = new Set<string>(["id", "email"]);
  if (!columns.every(column => allowedColumns.has(column))) {
    throw new Error("Unsupported column");
  }

  if (new Set(columns).size !== columns.length) {
    throw new Error("Columns must be unique");
  }

  const configuredColumns = Object.freeze([...columns]);

  return {
    async start(
      sink: CsvSink,
      path: string
    ): Promise<WritingCsvExport> {
      if (!path.trim()) {
        throw new Error("Export path is required");
      }

      try {
        await sink.open(path);
        await sink.writeLine(configuredColumns.join(","));
      } catch (error) {
        try {
          await sink.abort();
        } catch {
          // Giữ lỗi ban đầu; adapter phải ghi nhận cleanup failure.
        }
        throw error;
      }

      let state: "writing" | "finished" | "failed" | "aborted" = "writing";
      let busy = false;
      let rowsWritten = 0;

      function assertWritable(): void {
        if (state !== "writing") {
          throw new Error("Export is not writable");
        }
        if (busy) {
          throw new Error("Previous export operation is still running");
        }
      }

      async function abortAfterFailure(): Promise<void> {
        state = "failed";
        try {
          await sink.abort();
        } catch {
          // Không che lỗi ghi/đóng ban đầu.
        }
      }

      return {
        async writeRow(row: CsvRow): Promise<void> {
          assertWritable();

          const line = configuredColumns
            .map(column => encodeCsvCell(row[column]))
            .join(",");

          busy = true;
          try {
            await sink.writeLine(line);
            rowsWritten += 1;
          } catch (error) {
            await abortAfterFailure();
            throw error;
          } finally {
            busy = false;
          }
        },

        async finish(): Promise<ExportReceipt> {
          assertWritable();

          busy = true;
          try {
            await sink.close();
            state = "finished";

            return Object.freeze({
              path,
              rowsWritten
            });
          } catch (error) {
            await abortAfterFailure();
            throw error;
          } finally {
            busy = false;
          }
        },

        async abort(): Promise<void> {
          if (state === "finished" || state === "failed" || state === "aborted") {
            return;
          }
          if (busy) {
            throw new Error("Previous export operation is still running");
          }

          state = "aborted";
          try {
            await sink.abort();
          } catch (error) {
            state = "failed";
            throw error;
          }
        }
      };
    }
  };
}

function encodeCsvCell(value: string): string {
  return '"' + value.replaceAll('"', '""') + '"';
}
```

API mới có một số bảo đảm:

- Cấu hình cột được kiểm tra **trước khi** có thể start.
- Chỉ object đã start thành công mới có method ghi.
- Header được ghi ngay trong bước start; caller không thể quên một bước setup riêng.
- Ghi và finish không cho chạy chồng lấn trên cùng writer.
- Khi write/close lỗi, trạng thái chuyển sang failed và cố gắng abort.
- Caller có thể abort chủ động; abort lặp sau trạng thái terminal không tạo thêm side effect.
- Sau finish, writer cũ bị runtime guard từ chối thao tác tiếp theo.
- Path và số dòng thực ghi được giữ trong receipt.

### 6.3. Typestate không thay thế mọi runtime guard

TypeScript kiểm tra kiểu ở compile time, nhưng object vẫn có thể được giữ qua nhiều alias:

```ts
const writer = await configureCsvExport(["id"]).start(sink, "x.csv");
const sameWriter = writer;

await writer.finish();

// sameWriter vẫn có kiểu WritingCsvExport ở compile time.
await sameWriter.writeRow({ id: "C-2", email: "b@example.test" });
```

Vì vậy, ví dụ vẫn giữ **runtime state guard** để chặn use-after-finish, lỗi I/O và gọi đồng thời. Typestate giúp ngăn một số sai lầm ở giai đoạn đầu; runtime guard bảo vệ các tham chiếu đã tồn tại và transition không thể biểu diễn hoàn toàn bằng type.

Nếu dùng ngôn ngữ có ownership/linear types hoặc API có thể tiêu thụ giá trị cũ, mức bảo vệ compile-time có thể mạnh hơn. Không nên tuyên bố TypeScript interface tự vô hiệu hóa mọi alias.

### 6.4. Caller mới

```ts
const configured = configureCsvExport(["id", "email"]);
const writer = await configured.start(sink, "customers.csv");

await writer.writeRow({
  id: "C-001",
  email: "a@example.test"
});

await writer.writeRow({
  id: "C-002",
  email: "b@example.test"
});

const receipt = await writer.finish();
```

Chuỗi gọi vẫn tồn tại, vì file export thực sự có lifecycle. Nhưng **mỗi giai đoạn có API tương ứng**, và caller không cần tự gọi configure/open/header theo nhiều bước rời rạc.

## 7. Khi nên dùng một hàm điều phối thay vì API nhiều bước?

Nếu caller chỉ muốn “xuất các dòng này thành một file”, không cần giữ writer sau khi hàm trả về. Có thể cung cấp API **một bước** bao trọn lifecycle:

```ts
async function exportCsv(
  sink: CsvSink,
  path: string,
  columns: ReadonlyArray<CsvColumn>,
  rows: ReadonlyArray<CsvRow>
): Promise<ExportReceipt> {
  const configured = configureCsvExport(columns);
  const writer = await configured.start(sink, path);

  try {
    for (const row of rows) {
      await writer.writeRow(row);
    }
    return await writer.finish();
  } catch (error) {
    try {
      await writer.abort();
    } catch {
      // Ghi log lỗi cleanup ở adapter; giữ lỗi gốc của export.
    }
    throw error;
  }
}
```

Đây là hình dạng phù hợp khi **caller không cần kiểm soát từng bước**. Nếu vòng lặp hoặc xử lý nguồn dữ liệu ném lỗi, catch gọi `writer.abort()` để giải phóng sink. Nếu write đã tự chuyển writer sang failed và abort best-effort, lời gọi abort tiếp theo là no-op theo contract của ví dụ. Adapter thực tế phải ghi nhận lỗi cleanup mà không che lỗi gốc.

### 7.1. Chọn API theo nhu cầu caller

| Nhu cầu | Thiết kế phù hợp |
| --- | --- |
| Chỉ thực hiện một thao tác hoàn chỉnh | Hàm/use case một bước |
| Cần cấu hình rồi bắt đầu, caller không can thiệp giữa các giai đoạn | Factory trả object đã cấu hình |
| Cần stream dữ liệu lớn theo từng dòng | Typestate writer hoặc stream abstraction có lifecycle rõ |
| Cần nhiều trạng thái và transition có nghiệp vụ | State machine tường minh |
| Cần tùy chọn nhiều tham số trước khi build | Builder, nhưng build phải validate |
| Cần quản lý tài nguyên lexical scope | `try/finally` hoặc resource scope phù hợp runtime |

Không chọn typestate chỉ vì nó mới lạ. Nếu một hàm ngắn có thể đóng gói toàn bộ chuỗi, API một bước thường dễ hiểu hơn.

## 8. State machine tường minh khi lifecycle phức tạp

Typestate phù hợp với các giai đoạn tương đối tuyến tính. Nếu đối tượng có nhiều transition, retry, pause/resume, cancel hoặc recovery, nên mô hình hóa **state machine** rõ ràng.

Ví dụ một export job có trạng thái:

```text
CREATED
  -> CONFIGURED
      -> RUNNING
          -> COMPLETED
          -> FAILED
          -> CANCELLED

FAILED -> RETRY_PENDING (nếu policy cho phép)
CANCELLED -> terminal
COMPLETED -> terminal
```

Không phải mọi transition đều hợp lệ. Ví dụ `COMPLETED -> RUNNING` không được phép; `FAILED -> RETRY_PENDING` chỉ hợp lệ khi lỗi retryable và số lần thử còn cho phép.

### 8.1. Khai báo state và event

```ts
type ExportJobState =
  | "CREATED"
  | "CONFIGURED"
  | "RUNNING"
  | "COMPLETED"
  | "FAILED"
  | "CANCELLED";

type ExportJobEvent =
  | { type: "CONFIGURE" }
  | { type: "START" }
  | { type: "COMPLETE" }
  | { type: "FAIL" }
  | { type: "CANCEL" };

function transition(
  state: ExportJobState,
  event: ExportJobEvent
): ExportJobState {
  const transitions: Record<
    ExportJobState,
    Partial<Record<ExportJobEvent["type"], ExportJobState>>
  > = {
    CREATED: { CONFIGURE: "CONFIGURED", CANCEL: "CANCELLED" },
    CONFIGURED: { START: "RUNNING", CANCEL: "CANCELLED" },
    RUNNING: {
      COMPLETE: "COMPLETED",
      FAIL: "FAILED",
      CANCEL: "CANCELLED"
    },
    COMPLETED: {},
    FAILED: {},
    CANCELLED: {}
  };

  const next = transitions[state][event.type];
  if (!next) {
    throw new Error(
      "Invalid transition: " + state + " -> " + event.type
    );
  }
  return next;
}
```

Bảng transition là nguồn có thể review và test. Trong production, state có thể được lưu trong database hoặc workflow engine; khi đó cần atomic transition/version check để hai worker không cùng chuyển trạng thái từ một snapshot cũ.

### 8.2. Khi nào state machine đáng dùng?

- Có nhiều nhánh success/failure/cancel/retry.
- Trạng thái tồn tại lâu qua nhiều request hoặc process.
- Event có thể đến không đúng thứ tự.
- Có concurrency hoặc nhiều worker cùng xử lý.
- Audit cần biết transition nào đã xảy ra và vì sao.
- Trạng thái terminal phải chặn mọi thao tác tiếp theo.

Với một exporter ngắn, state machine đầy đủ có thể quá nặng. Với workflow thanh toán, đơn hàng hoặc provisioning, state machine có thể làm **contract và transition rõ ràng hơn** nhiều cờ boolean rời rạc.

## 9. Kiểm thử contract của thứ tự gọi

Test không chỉ cần xác minh output cuối. Cần xác minh **chuỗi operation**, các transition sai và hành vi khi lỗi.

### 9.1. Fake sink ghi trace

```ts
import { describe, expect, it } from "vitest";

function createFakeSink(options?: {
  failOnWriteNumber?: number;
  failOnOpen?: boolean;
}) {
  const trace: string[] = [];
  const lines: string[] = [];
  let writeNumber = 0;

  const sink: CsvSink = {
    async open(path) {
      trace.push("open:" + path);
      if (options?.failOnOpen) {
        throw new Error("Disk open failed");
      }
    },

    async writeLine(line) {
      writeNumber += 1;
      trace.push("write:" + line);

      if (writeNumber === options?.failOnWriteNumber) {
        throw new Error("Disk write failed");
      }

      lines.push(line);
    },

    async close() {
      trace.push("close");
    },

    async abort() {
      trace.push("abort");
    }
  };

  return { sink, trace, lines };
}
```

Trace cho phép kiểm tra thứ tự thực tế, không chỉ kết quả. Fake này không mô phỏng buffering, partial write hay durability; adapter filesystem cần test riêng.

### 9.2. Test đường thành công

```ts
describe("configured CSV export", () => {
  it("mở, ghi header, ghi từng dòng tuần tự rồi đóng", async () => {
    const fake = createFakeSink();
    const configured = configureCsvExport(["id", "email"]);
    const writer = await configured.start(
      fake.sink,
      "customers.csv"
    );

    await writer.writeRow({
      id: "C-1",
      email: "a@example.test"
    });
    await writer.writeRow({
      id: "C-2",
      email: "b@example.test"
    });

    const receipt = await writer.finish();

    expect(fake.trace).toEqual([
      "open:customers.csv",
      'write:"id","email"',
      'write:"C-1","a@example.test"',
      'write:"C-2","b@example.test"',
      "close"
    ]);

    expect(fake.lines).toEqual([
      '"id","email"',
      '"C-1","a@example.test"',
      '"C-2","b@example.test"'
    ]);

    expect(receipt).toEqual({
      path: "customers.csv",
      rowsWritten: 2
    });
  });
});
```

Test xác minh header được ghi trong start, dữ liệu theo đúng thứ tự và close sau các dòng. Nếu thứ tự dòng quan trọng, await tuần tự là một phần contract.

### 9.3. Test cấu hình không hợp lệ trước I/O

```ts
it("từ chối cột rỗng hoặc trùng trước khi mở sink", async () => {
  const fake = createFakeSink();

  expect(() => configureCsvExport([]))
    .toThrow("At least one column is required");

  expect(() => configureCsvExport(["id", "id"]))
    .toThrow("Columns must be unique");

  expect(fake.trace).toEqual([]);
});
```

Validation ở factory ngăn tạo một cấu hình không hợp lệ. Không nên đợi tới `writeRow` mới phát hiện header sai.

### 9.4. Test write sau finish và finish hai lần

```ts
it("không cho ghi hoặc finish lại sau khi đã hoàn tất", async () => {
  const fake = createFakeSink();
  const writer = await configureCsvExport(["id"])
    .start(fake.sink, "one.csv");

  await writer.finish();

  await expect(writer.writeRow({
    id: "C-1",
    email: "a@example.test"
  })).rejects.toThrow("Export is not writable");

  await expect(writer.finish())
    .rejects.toThrow("Export is not writable");

  expect(fake.trace).toEqual([
    "open:one.csv",
    'write:"id"',
    "close"
  ]);
});
```

Dù type system không vô hiệu hóa alias cũ, runtime guard vẫn bảo vệ object sau transition terminal.

### 9.5. Test lỗi ghi sẽ abort và chuyển sang failed

```ts
it("abort khi ghi dòng lỗi và không tiếp tục ghi", async () => {
  const fake = createFakeSink({ failOnWriteNumber: 2 });
  const writer = await configureCsvExport(["id"])
    .start(fake.sink, "broken.csv");

  await expect(writer.writeRow({
    id: "C-1",
    email: "a@example.test"
  })).rejects.toThrow("Disk write failed");

  expect(fake.trace).toEqual([
    "open:broken.csv",
    'write:"id"',
    'write:"C-1"',
    "abort"
  ]);

  await expect(writer.writeRow({
    id: "C-2",
    email: "b@example.test"
  })).rejects.toThrow("Export is not writable");
});
```

Không tăng `rowsWritten` khi write thất bại. Nếu adapter có thể ghi một phần dòng rồi ném lỗi, file có thể chứa dữ liệu không hoàn chỉnh; abort phải xóa/quarantine file hoặc đánh dấu failed theo contract storage.

### 9.6. Test caller hủy chủ động

```ts
it("abort khi caller dừng export và không cho ghi tiếp", async () => {
  const fake = createFakeSink();
  const writer = await configureCsvExport(["id"])
    .start(fake.sink, "cancelled.csv");

  await writer.abort();
  await writer.abort();

  expect(fake.trace).toEqual([
    "open:cancelled.csv",
    'write:"id"',
    "abort"
  ]);

  await expect(writer.writeRow({
    id: "C-1",
    email: "a@example.test"
  })).rejects.toThrow("Export is not writable");
});
```

Abort chủ động được idempotent trong contract của ví dụ: gọi lặp sau khi đã abort không tạo thêm side effect. Adapter thực tế cần xác định rõ abort sau close hoặc sau lỗi có được phép không.

### 9.7. Test start lỗi cũng cleanup

```ts
it("abort nếu ghi header thất bại", async () => {
  const fake = createFakeSink({ failOnWriteNumber: 1 });

  await expect(
    configureCsvExport(["id"]).start(fake.sink, "header.csv")
  ).rejects.toThrow("Disk write failed");

  expect(fake.trace).toEqual([
    "open:header.csv",
    'write:"id"',
    "abort"
  ]);
});
```

```ts
it("abort nếu open thất bại một phần", async () => {
  const fake = createFakeSink({ failOnOpen: true });

  await expect(
    configureCsvExport(["id"]).start(fake.sink, "open-failed.csv")
  ).rejects.toThrow("Disk open failed");

  expect(fake.trace).toEqual([
    "open:open-failed.csv",
    "abort"
  ]);
});
```

Nếu `open` thất bại, implementation vẫn gọi abort; contract `CsvSink.abort` phải cho phép cleanup an toàn cả khi open chỉ hoàn tất một phần. Nếu adapter không thể bảo đảm điều này, cần định nghĩa rõ trạng thái mở thất bại và cách giải phóng tài nguyên.

### 9.8. Test hai thao tác async không chạy chồng

```ts
it("từ chối write thứ hai khi write trước còn đang chạy", async () => {
  let releaseFirstWrite: () => void = () => {};
  let firstRowStarted = false;

  const gate = new Promise<void>(resolve => {
    releaseFirstWrite = resolve;
  });

  const sink: CsvSink = {
    async open() {},
    async writeLine(line) {
      if (line.startsWith('"C-1"')) {
        firstRowStarted = true;
        await gate;
      }
    },
    async close() {},
    async abort() {}
  };

  const writer = await configureCsvExport(["id"])
    .start(sink, "sequential.csv");

  const first = writer.writeRow({
    id: "C-1",
    email: "a@example.test"
  });

  expect(firstRowStarted).toBe(true);

  await expect(writer.writeRow({
    id: "C-2",
    email: "b@example.test"
  })).rejects.toThrow("Previous export operation is still running");

  releaseFirstWrite();
  await first;
  await writer.finish();
});
```

Đây là lựa chọn thiết kế của ví dụ: writer từ chối concurrent calls để bảo vệ thứ tự. API khác có thể serialize operations vào queue thay vì reject; khi ấy queue ordering, backpressure và lỗi một phần cần contract/test riêng.

## 10. Phân biệt thứ tự gọi với các vấn đề lân cận

### 10.1. Temporal Coupling và Long Method

Một method dài có thể điều phối đúng thứ tự, nhưng caller không phải nhớ từng bước nếu toàn bộ flow được đóng gói. Ngược lại, một API gồm nhiều method rất ngắn vẫn có temporal coupling nếu thứ tự ngầm.

### 10.2. Temporal Coupling và Shotgun Surgery

Nếu mỗi caller tự gọi `initialize → configure → open → close`, thay đổi giao thức có thể buộc sửa nhiều caller — vừa có temporal coupling vừa có nguy cơ Shotgun Surgery. Orchestrator/typestate API có thể tập trung protocol.

### 10.3. Temporal Coupling và Global State

Một singleton cần `initialize()` trước khi mọi module sử dụng có thể tạo global temporal coupling. Thứ tự bootstrap trở thành phụ thuộc ẩn toàn ứng dụng. Đưa cấu hình vào constructor hoặc composition root thường rõ hơn.

### 10.4. Temporal Coupling và race condition

Hai thao tác async cùng dựa vào state có thể interleave: `writeRow` và `finish` chạy đồng thời. Nếu không có serialization/lock/state guard, sink có thể đóng trong khi write chưa xong. Đây là vấn đề concurrency phát sinh từ lifecycle và thứ tự.

### 10.5. Temporal Coupling và transaction semantics

`begin → mutate → commit/rollback` là trình tự có chủ đích. Nhưng nếu caller có thể quên rollback hoặc giữ transaction quá lâu, nên dùng transaction scope/callback để lifecycle được quản lý ở một nơi. Không xóa thứ tự nghiệp vụ; **đóng gói và bảo vệ nó**.

## 11. Các kỹ thuật cải thiện API

| Kỹ thuật | Khi phù hợp | Cần tránh |
| --- | --- | --- |
| **Constructor/factory validation** | Object cần đủ cấu hình mới hoạt động | Constructor làm I/O dài hoặc khó quản lý lỗi |
| **Typestate** | Lifecycle tuyến tính, số giai đoạn rõ | Quá nhiều type cho mọi tổ hợp tùy chọn |
| **State machine** | Nhiều transition, retry, cancel, terminal states | Boolean rời rạc không có transition table |
| **Single operation/orchestrator** | Caller không cần điều khiển từng bước | Một hàm khổng lồ gom mọi trách nhiệm |
| **Builder** | Cấu hình nhiều tùy chọn trước khi build | Builder cho phép build cấu hình không hợp lệ |
| **Resource scope / try-finally** | File, socket, transaction, lock | Cleanup chỉ ở happy path |
| **Idempotent operation** | Retry/call lặp có thể xảy ra | Gọi lặp tạo side effect trùng |
| **Command queue** | Nhiều thao tác cần tuần tự hóa | Queue không có backpressure/cancel/error contract |

### 11.1. Đưa cấu hình bắt buộc vào constructor/factory

Nếu object không thể tồn tại hợp lệ khi chưa có columns, hãy tạo nó qua `configureCsvExport(columns)` và chỉ trả object đã cấu hình. Không cần một object chưa cấu hình với hàng loạt method luôn ném lỗi.

### 11.2. Dùng typestate cho lifecycle tuyến tính

Các trạng thái có thể mô hình hóa bằng interface khác nhau. Caller chỉ nhận `WritingCsvExport` sau start thành công. Hữu ích cho builder, parser, request signing, connection setup hoặc stream writer.

### 11.3. Dùng state machine cho lifecycle không tuyến tính

Nếu có pause/resume/retry/cancel, dùng union state và transition function tường minh. Có thể lưu state trong database và dùng version/compare-and-swap để bảo vệ concurrency.

### 11.4. Dùng orchestrator khi caller chỉ cần kết quả

Một `exportCsv(...)`, `processPayment(...)` hoặc `createInvoice(...)` có thể đóng gói nhiều bước. Caller truyền input và nhận result; thứ tự không bị nhân bản ở mỗi nơi. Orchestrator vẫn phải tôn trọng transaction và lỗi.

### 11.5. Dùng scope cho tài nguyên

Với tài nguyên cần close, đặt acquisition và release trong một scope. `try/finally` là lựa chọn phổ biến; ngôn ngữ/runtime hỗ trợ resource management có thể cung cấp cú pháp tương ứng. Quan trọng là cleanup xảy ra trên mọi đường thoát.

### 11.6. Idempotency cho thao tác có thể lặp

Không phải mọi method có thể gọi lại an toàn. `finish()` trong ví dụ là terminal và lần thứ hai bị từ chối. Một lệnh payment capture có thể cần idempotency key để retry không capture hai lần. Chọn contract rõ: reject repeated call, return cached result, hoặc idempotent theo key; không để hành vi tùy implementation.

## 12. Những lỗi thường gặp khi refactor

### 12.1. Chỉ đổi tên method nhưng giữ thứ tự ngầm

Đổi `open()` thành `start()` không làm caller biết cần configure trước hoặc phải cleanup sau. API phải thể hiện transition hoặc đóng gói protocol.

### 12.2. Thêm boolean mà không mô hình hóa trạng thái

Thêm `isReady`, `isStarted` và `isDone` có thể tạo nhiều tổ hợp không hợp lệ. Dùng discriminated union/state machine hoặc object theo giai đoạn rõ ràng.

### 12.3. Constructor làm I/O bất đồng bộ

Constructor không thể await. Nếu khởi tạo cần network/DB, dùng static factory bất đồng bộ trả object đã sẵn sàng hoặc inject adapter đã được bootstrap. Đừng tạo object “nửa khởi tạo” rồi yêu cầu caller nhớ `initialize`.

### 12.4. Typestate giả nhưng vẫn expose mọi method

Nếu mọi type đều có `open`, `write`, `finish` và chỉ dựa vào runtime throw, typestate không giúp compiler. Mỗi giai đoạn cần bề mặt API phù hợp; runtime guard vẫn cần cho alias và cast.

### 12.5. Quên cleanup khi callback hoặc nguồn dữ liệu lỗi

Writer có thể abort khi sink.write lỗi nhưng caller vẫn có thể lỗi khi đọc nguồn rows trước lần write tiếp theo. Scope phải quản lý toàn bộ lifecycle; không để cleanup phụ thuộc vào caller nhớ một lệnh ở cuối.

### 12.6. Nuốt lỗi cleanup hoặc che lỗi gốc

Nếu write lỗi và abort cũng lỗi, không nên thay lỗi write ban đầu bằng lỗi abort mà không có chủ đích. Có thể giữ lỗi gốc và log/attach cleanup failure; contract cần quy định.

### 12.7. Cho phép async operation chạy đồng thời mà không xác định semantics

Nếu sink không hỗ trợ concurrent writes, API cần serialize/reject. Nếu hỗ trợ, cần xác định ordering, cancellation, backpressure và lỗi. Đừng để kết quả phụ thuộc timing ngẫu nhiên.

### 12.8. Dùng state machine quá mức

Một object có hai bước cố định có thể chỉ cần factory và một method. Một state machine 20 trạng thái cho helper thuần làm tăng chi phí hiểu. Chọn độ phức tạp tương ứng lifecycle thật.

### 12.9. Chỉ test happy path

Test thành công không phát hiện write sau close, double finish, open/header failure, abort failure hoặc concurrent calls. Test transition sai là phần quan trọng của contract.

### 12.10. Tin compile-time type như security boundary

Typestate giúp code TypeScript được type-check, nhưng cast, JavaScript caller và stale alias vẫn có thể gọi sai. Kiểm tra runtime và authorization vẫn cần thiết khi có dữ liệu/side effect nhạy cảm.

## 13. Đánh giá bằng test, history và chỉ số

Không dùng số method hoặc số trạng thái làm tiêu chí duy nhất. Hãy theo dõi bằng chứng cho thấy giao thức có rõ và lỗi thứ tự gọi có giảm không.

| Tín hiệu | Có thể cho biết | Giới hạn |
| --- | --- | --- |
| Số lỗi `not initialized` / `already closed` | Caller vi phạm lifecycle | Có thể bị log thiếu hoặc lỗi mapping |
| Số caller phải gọi setup lặp lại | Protocol bị phân tán | Setup có thể là bước hợp lệ |
| Số trạng thái biểu diễn bằng boolean | Độ phức tạp trạng thái ẩn | Boolean đơn lẻ không luôn xấu |
| Số transition được định nghĩa/test | Mức bao phủ state machine | Test có thể không kiểm tra side effect |
| Số đường lỗi không cleanup | Rủi ro resource leak | Cần integration/fault injection |
| Số concurrent operation trên cùng object | Nguy cơ race | Có thể API chủ ý hỗ trợ concurrency |
| Số caller tự điều phối cùng chuỗi | Shotgun Surgery nếu protocol đổi | Caller có thể có workflow khác nhau |
| Số lần gọi method terminal lặp | Contract idempotency chưa rõ | Retry có thể hợp lệ nếu thiết kế idempotent |
| Thời gian test setup | API có thể khó tạo trạng thái hợp lệ | Test fixture phức tạp đôi khi là domain thật |
| Số loại lỗi transition | State contract rõ hơn | Không tối ưu chỉ để giảm số lỗi được ghi nhận |

### 13.1. Dùng Git history để tìm protocol đã bị sửa nhiều lần

```bash
git log --oneline --all --grep="not initialized"
git log -G "already open|already closed|must call|not writable" -- src/
git log -G "isOpen|isReady|isCommitted|isInitialized" -- src/
```

Đọc diff để xem bug bắt nguồn từ **caller gọi sai thứ tự**, implementation không xử lý lỗi hay contract thiếu. Một commit thêm guard có thể là cải tiến hợp lệ, không tự chứng minh thiết kế tệ.

### 13.2. Kiểm tra từng transition bằng bảng

| From | Event | To | Hợp lệ? | Side effect |
| --- | --- | --- | --- | --- |
| Configured | Start | Writing | Có | Open sink, write header |
| Writing | WriteRow | Writing | Có | Append one row |
| Writing | Finish | Finished | Có | Close sink |
| Writing | Write failure | Failed | Có | Abort best-effort |
| Finished | WriteRow | — | Không | Không I/O |
| Finished | Finish | — | Không | Không I/O |
| Failed | WriteRow | — | Không | Không I/O |
| Configured | Finish | — | Không | Không mở sink |

Nếu có retry/cancel, thêm transition tương ứng cùng điều kiện. Bảng phải phản ánh **hợp đồng thật**, không phải mọi transition tưởng tượng.

## 14. Workflow refactoring

```mermaid
flowchart TD
    A["Tìm object có setup/lifecycle methods"] --> B["Đọc tất cả caller và nhánh lỗi"]
    B --> C["Liệt kê state và thứ tự hợp lệ"]
    C --> D{"Caller có phải tự nhớ protocol?"}
    D -- "Không" --> E["Giữ API, ghi rõ contract nếu cần"]
    D -- "Có" --> F["Chọn API theo nhu cầu caller"]
    F --> G{"Lifecycle tuyến tính?"}
    G -- "Có" --> H["Factory + typestate"]
    G -- "Không" --> I["State machine tường minh"]
    H --> J["Đóng gói cleanup và lỗi async"]
    I --> J
    J --> K["Test success, invalid transition, failure, concurrency"]
    K --> L{"Mọi transition và side effect được bảo vệ?"}
    L -- "Không" --> M["Sửa contract/state/ownership"]
    M --> F
    L -- "Có" --> N["Chuyển caller và loại protocol cũ"]
```

### Bước 1 — Tìm object có lifecycle

Tìm setup/open/start/connect/commit/close/dispose và các cờ state. Khoanh vùng caller, không refactor chỉ từ tên method.

### Bước 2 — Liệt kê thứ tự hiện tại

Viết chuỗi happy path, mọi nhánh lỗi, early return, retry và cancellation. Xác định thao tác nào có side effect và tài nguyên nào cần cleanup.

### Bước 3 — Ghi trạng thái và transition hợp lệ

Đặt tên trạng thái bằng ngôn ngữ nghiệp vụ/kỹ thuật. Xác định trạng thái terminal, transition idempotent và transition bị cấm.

### Bước 4 — Chọn abstraction đúng

- Constructor/factory nếu cần cấu hình trước.
- Typestate nếu các giai đoạn tuần tự và ít nhánh.
- State machine nếu có nhiều transition.
- Orchestrator một bước nếu caller không cần lifecycle.
- Resource scope nếu có acquire/release.

### Bước 5 — Chuyển precondition vào API

Không để method public xuất hiện trước khi object sẵn sàng. Trả về type/giao diện của giai đoạn tiếp theo; giữ runtime guard cho alias, cast và state thực.

### Bước 6 — Đóng gói cleanup và lỗi

Xác định ai gọi abort/close, khi nào, nếu cleanup lỗi thì giữ lỗi nào, có thể retry không và object sau lỗi còn dùng được không.

### Bước 7 — Kiểm thử transition và side effect

Test đúng thứ tự, sai thứ tự, lặp, failure tại từng bước, concurrent calls và resource cleanup. Dùng fake cho unit tests, adapter thật cho integration tests.

### Bước 8 — Chuyển caller từng bước

Chuyển một caller, giữ contract tương thích khi cần, tìm mọi reference cũ và loại API setup cũ khi không còn consumer.

### Bước 9 — Đánh giá lại độ phức tạp

Nếu API mới có quá nhiều type/interface hoặc caller phải gọi nhiều tầng hơn, xem lại. Mục tiêu là **giao thức rõ hơn**, không phải tạo nhiều abstraction hơn.

## 15. Bài tập vận dụng

### Bài tập A — Khởi tạo client

Một class có `initialize()`, `fetch()` và `close()`. Một số caller quên initialize; một số caller không close khi fetch lỗi. Bạn sẽ thay API thế nào?

*Gợi ý:* Xem có thể khởi tạo bằng async factory hoặc composition root; dùng scope/try-finally cho close. Nếu client phải giữ lâu và reconnect, state machine có thể phù hợp.

### Bài tập B — Builder cấu hình thiếu

`EmailBuilder` cho phép `send()` dù chưa có recipient hoặc subject. Có nên thêm hai boolean `hasRecipient` và `hasSubject`?

*Gợi ý:* Factory/typestate hoặc validation ở `build()` để chỉ tạo message hợp lệ. Nếu subject có thể optional theo contract, đừng bắt buộc vô lý.

### Bài tập C — Transaction bị commit hai lần

Một transaction object cho phép `commit()` hai lần; lần hai trả success giả. Hợp đồng nên là gì?

*Gợi ý:* Xác định commit idempotent hay terminal reject. Nếu database transaction chỉ được commit một lần, state machine/runtime guard và test double commit.

### Bài tập D — Ghi stream đồng thời

Hai caller cùng gọi `write()` trên một stream. Có nên queue hay reject?

*Gợi ý:* Theo contract stream, ordering, backpressure và concurrency. Nếu queue, test thứ tự và lỗi queue; nếu reject, báo lỗi rõ và test overlap.

### Bài tập E — Lỗi giữa open và header

`open()` thành công nhưng ghi header thất bại. Tài nguyên phải được xử lý ra sao?

*Gợi ý:* Abort/close best-effort theo contract sink, giữ lỗi gốc, log lỗi cleanup. Test chính xác trace và trạng thái terminal.

### Bài tập F — Typestate có ngăn mọi lỗi không?

Một writer đã finish vẫn còn reference cũ có kiểu `WritingCsvExport`. Vì sao compiler vẫn cho gọi `writeRow`?

*Gợi ý:* Alias vẫn giữ kiểu cũ; TypeScript không tiêu thụ object reference. Runtime guard vẫn cần hoặc dùng mô hình ownership/linear type mạnh hơn nếu ngôn ngữ hỗ trợ.

### Bài tập G — API một bước hay state machine?

Một hàm upload file luôn thực hiện open → stream → close, caller không can thiệp. Có cần expose ba method không?

*Gợi ý:* Một use case/orchestrator một bước thường đơn giản hơn, với cleanup bên trong. Chỉ expose lifecycle nếu caller thực sự cần stream/control từng phần.

### Bài tập H — Worker và trạng thái persisted

Hai worker cùng đọc job `RUNNING` và một worker finish trong khi worker kia retry. State machine in-memory có đủ không?

*Gợi ý:* Không. Cần transition atomic/version check hoặc lock ở storage/workflow engine, cùng idempotency và test concurrency.

### Bài tập I — Lỗi “not initialized” chỉ xảy ra production

Test gọi initialize trong beforeEach, production có một đường code khác không gọi. Bằng chứng này nói gì?

*Gợi ý:* Test setup đang che protocol. Tìm caller thực tế, chuyển initialization vào factory/composition root hoặc typestate, thêm test cho từng entry point.

### Bài tập J — Boolean state explosion

Một object có `isOpen`, `isConfigured`, `isClosed`, `hasFailed`. Có bao nhiêu tổ hợp có thể biểu diễn và cách giảm?

*Gợi ý:* Bốn boolean có 16 tổ hợp, nhiều tổ hợp vô nghĩa. Dùng discriminated union/state machine hoặc object theo giai đoạn để chỉ biểu diễn trạng thái hợp lệ.

### Bài tập K — Close lỗi và retry

`finish()` gọi close, close lỗi. Có nên cho gọi finish lần nữa?

*Gợi ý:* Theo contract resource. Có adapter cho phép retry close, có adapter không. Định nghĩa state FAILED/close-pending và test; đừng tự coi object vẫn WRITING.

### Bài tập L — Gọi finish trong finally

Caller dùng `try { write } finally { finish }`. Nếu write lỗi, finish có thể đóng file như hoàn tất và tạo output một phần. Nên dùng gì?

*Gợi ý:* Phân biệt finish thành công với abort khi lỗi; dùng scope quản lý terminal action theo kết quả. Không dùng cùng một cleanup method cho complete và cancel nếu semantics khác.

### Phiếu review Temporal Coupling

```text
Object/API:                 CsvExporter
Thứ tự caller phải nhớ:    configure -> open -> write* -> finish
State hiện tại:             Configured, Writing, Finished, Failed
Method chỉ hợp lệ khi:     writeRow/finish ở Writing
Lỗi sai thứ tự:             Not configured, Not writable, Already finished
Side effects:               Open sink, write header/rows, close/abort
Rủi ro async:                Concurrent write/finish, lỗi partial write
API mới:                     configure -> ConfiguredExport.start -> Writer
Compile-time guard:         Chỉ WritingExport có writeRow/finish
Runtime guard:               State terminal, busy flag, failed state
Cleanup owner:               Writer/start scope, abort best-effort
Test:                        Success trace, invalid order, failure, overlap
Không làm:                   Không thêm boolean rời rạc cho mọi bước
Tiêu chí thành công:         Protocol rõ, caller không tự quản lý hidden order
```

## Ghi nhớ

**Phát hiện đối tượng phải được gọi theo thứ tự ngầm mới hoạt động đúng bằng cách đọc caller, trạng thái, method lifecycle và các nhánh lỗi.** Một giao thức có thứ tự có thể hoàn toàn hợp lệ, nhưng không nên buộc caller phải ghi nhớ những bước ẩn như configure → open → write → finish. Hãy biểu diễn giai đoạn bằng **typestate** khi lifecycle tuyến tính, dùng **state machine** khi có nhiều transition, hoặc đóng gói toàn bộ quy trình trong **một use case/scope** khi caller không cần kiểm soát từng bước. Bảo vệ cả compile time lẫn runtime, nhất là với alias, async, lỗi I/O, cleanup và concurrent calls. Kiểm thử đường thành công, transition sai, thao tác lặp, lỗi giữa chừng và thứ tự side effect. Kết quả tốt là **protocol rõ ràng, tài nguyên được quản lý đúng và caller không thể vô tình sử dụng object ở sai giai đoạn**.
