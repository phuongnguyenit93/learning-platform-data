# Nhận diện lớp con không dùng hoặc từ chối hành vi được thừa hưởng (Refused Bequest)

Một ứng dụng quản lý tài liệu có lớp cha **MutableDocumentStore** với ba khả năng: đọc, ghi và xóa tài liệu. Nhóm triển khai thêm **AuditArchiveStore** để cho phép người dùng xem hồ sơ lưu trữ nhưng tuyệt đối không được sửa. Vì muốn dùng lại method đọc của hệ thống, lớp mới **extends MutableDocumentStore** rồi override **write()** và **remove()** để ném lỗi **READ_ONLY_ARCHIVE**. TypeScript vẫn cho phép truyền AuditArchiveStore vào mọi nơi yêu cầu MutableDocumentStore. Một job tự động lưu bản nháp, vốn tin rằng đối tượng được nhận hỗ trợ ghi, bất ngờ thất bại lúc chạy.

Đây là tình huống điển hình của **Refused Bequest (từ chối di sản được thừa hưởng)**, một biểu hiện của **Inappropriate Inheritance (kế thừa không phù hợp)**. Lớp con nhận một tập hành vi hoặc trách nhiệm từ lớp cha nhưng **không cần, không thể thực hiện hoặc phải vô hiệu hóa một phần**. Quan hệ kế thừa lúc đó có thể diễn đạt sai một khẳng định quan trọng: **“Mọi instance của lớp con đều có thể được dùng như lớp cha theo hợp đồng mà lớp cha công bố.”**

Trong chương **Kế thừa không phù hợp** của học phần **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, ta luyện nhận diện code smell bằng ngữ cảnh, test và bằng chứng về chi phí thay đổi; từ đó chọn refactoring phù hợp thay vì xóa mọi quan hệ **extends**. Bài tập trung vào phân biệt **không dùng** với **từ chối** hành vi được thừa hưởng, kiểm chứng khả năng thay thế (substitutability), và chọn **tách khả năng, chuyển sang composition, thu hẹp hierarchy hoặc giữ inheritance khi hợp đồng vẫn đúng**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **Refused Bequest** và phân biệt nó với việc lớp con **không tình cờ gọi** một method ở một use case cụ thể.
2. Nhận diện subclass phải **throw**, **no-op**, trả giá trị giả, đặt cờ tắt hoặc gọi **super** theo cách bất thường để tránh hành vi không phù hợp.
3. Phân tích hợp đồng kế thừa theo **Liskov Substitution Principle (LSP)**, điều kiện trước/sau, trạng thái và hành vi người gọi có thể quan sát.
4. Refactor ví dụ TypeScript từ **AuditArchiveStore extends MutableDocumentStore** sang các hợp đồng **DocumentReader**, **DocumentWriter** và **EditableDocumentStore**.
5. Chọn giữa **Replace Inheritance with Delegation/Composition**, **Extract Superclass**, **Extract Interface**, **Push Down Method/Field** và tổ chức theo capability.
6. Viết unit/contract test để kiểm tra khả năng thay thế, lỗi hợp lệ, dữ liệu cũ và compatibility khi đổi API.
7. Phân biệt kế thừa hợp lý với **mở rộng quá mức**, **subclass đặc biệt hóa hợp lệ** và những bất biến phải được bảo vệ ở database hay boundary khác.

## 2. “Di sản” trong quan hệ kế thừa thực sự bao gồm những gì?

Một subclass không chỉ nhận code có thể tái sử dụng. Nó còn nhận **một kỳ vọng sử dụng**. Nếu một API chấp nhận đối tượng kiểu **MutableDocumentStore**, người gọi được quyền dựa vào mọi khả năng đã được hợp đồng của kiểu đó hứa hẹn.

Di sản được thừa hưởng có thể gồm:

- **Public methods:** các thao tác mà người gọi có thể thực hiện.
- **Protected members:** state, helper và extension point lớp con được phép dùng.
- **Các invariant của lớp cha:** những trạng thái luôn phải đúng khi method kết thúc.
- **Điều kiện trước và sau:** đầu vào được chấp nhận, kết quả hoặc tác dụng phụ được cam kết.
- **Giao thức vòng đời:** thứ tự gọi, chính sách lỗi, khả năng retry hoặc thread-safety đã được công bố.
- **Khả năng thay thế qua kiểu cha:** những chỗ đang dùng base class có thể nhận subclass mà không cần phân nhánh đặc biệt.

**Refused Bequest** xuất hiện khi subclass về mặt khái niệm **không chấp nhận một phần di sản đó**. Chẳng hạn nó phải override một thao tác thành **throw UnsupportedOperation**, cấm đầu vào từng hợp lệ, làm method trở thành no-op, hoặc kế thừa nhiều API hoàn toàn không thuộc vai trò của nó.

### 2.1. Hai nhóm dấu hiệu không giống nhau

| Nhóm | Dấu hiệu | Mức độ đáng lo |
| --- | --- | --- |
| **Từ chối hành vi** | Override một method được hứa hẹn là hoạt động, nhưng luôn throw hoặc im lặng bỏ qua | Thường là bằng chứng mạnh của bất tương thích hợp đồng |
| **Không dùng hành vi** | Subclass không cần một nhóm public/protected method hoặc field rất lớn | Là tín hiệu cần xem xét; không tự chứng minh LSP bị vi phạm |
| **Ẩn hành vi** | Dùng override, type check, flag hay ép kiểu để người gọi không chạm vào một khả năng | Có thể làm hierarchy phức tạp và fragile |
| **Thay đổi semantics** | Method vẫn chạy nhưng phá postcondition, trả kết quả ngược hoặc đổi thứ tự side effect | Có thể vi phạm hợp đồng dù không throw |
| **Phụ thuộc implementation** | Subclass sửa protected state hoặc override hook để tránh logic cha | Dễ vỡ khi base class thay đổi |

Không nên đếm “method lớp con chưa gọi” rồi tự kết luận smell. Một subtype có thể **thừa hưởng trọn vẹn hợp đồng**, dù một luồng nghiệp vụ chưa dùng hết API. Bằng chứng quan trọng là **hành vi có phù hợp và có thể sử dụng hợp lệ không**, chứ không phải code coverage của từng method.

### 2.2. Refused Bequest không chỉ xảy ra trong OOP class

Một interface quá rộng buộc lớp triển khai phải trả lỗi **UNSUPPORTED**, một adapter phải cung cấp method không thể thực hiện, hoặc một framework base class bắt mọi plugin override hàng chục hook đều có thể biểu hiện vấn đề tương tự. Tên smell thường gắn với inheritance, nhưng nguyên nhân sâu hơn là **hợp đồng gom quá nhiều khả năng không cùng tồn tại ở mọi biến thể**.

## 3. Mô hình tư duy: subtype là một lời cam kết

Khi viết:

~~~ts
class Child extends Parent {
  // ...
}
~~~

bạn đang công bố một quan hệ về **kiểu và hành vi**. Trong những nơi mà hợp đồng Parent được dựa vào, Child phải giữ các bảo đảm của Parent hoặc làm chặt hơn theo cách **không gây bất ngờ cho client hợp lệ**.

Đây là trực giác cốt lõi của **Liskov Substitution Principle**: một đối tượng con có thể thay cho đối tượng cha mà **không phá tính đúng đắn được suy ra từ hợp đồng cha**.

### 3.1. Điều kiện trước, điều kiện sau và bất biến

Một cách xem hợp đồng là:

| Thành phần hợp đồng | Ví dụ trong kho tài liệu cho phép ghi | Subclass có thể làm gì sai? |
| --- | --- | --- |
| **Precondition** | Ghi được một tài liệu có ID và nội dung hợp lệ | Tự thêm điều kiện “không phải bản ghi archive”, trong khi caller không hề được báo |
| **Postcondition** | Ghi thành công thì lần đọc tuần tự tiếp theo thấy bản đã ghi | Trả thành công nhưng không ghi gì |
| **Invariant** | Tài liệu đã lưu không có ID rỗng, không lộ tham chiếu mutable | Subclass ghi state phá quy tắc lớp cha |
| **Error contract** | Đầu vào không hợp lệ hoặc lỗi lưu trữ có loại lỗi rõ | Ném **UNSUPPORTED** cho mọi lệnh ghi hợp lệ dù cha hứa hỗ trợ |
| **History/temporal constraint** | Sau thao tác xóa hợp lệ, lần đọc tiếp theo không còn tài liệu | Subclass bỏ qua xóa hoặc giữ bản cũ mà không nói rõ |

Trong hệ thống có cập nhật đồng thời, điều kiện “đọc thấy bản vừa ghi” cần được giới hạn bởi **mô hình consistency** của hợp đồng. Ví dụ của bài giả định một store trong bộ nhớ với các thao tác tuần tự để minh họa LSP; không áp nghĩa vụ read-after-write mạnh lên mọi hệ thống phân tán.

### 3.2. Không phải method override nào cũng sai

Một **PdfReportFormatter** và **CsvReportFormatter** có thể override **format()** khác nhau, miễn là cả hai thực hiện đúng hợp đồng định dạng đầu ra của kiểu cha. Một implementation có thể tối ưu cache hoặc dùng cấu trúc lưu khác mà caller không cần biết.

LSP không có nghĩa “kết quả byte phải giống lớp cha” hoặc “subclass không được có hành vi bổ sung”. Nó yêu cầu **khả năng thay thế theo ngữ nghĩa và cam kết đã được công bố**, không phải sự trùng nhau của thuật toán.

## 4. Những tín hiệu nhận diện ngay trong code

### 4.1. Override một method chỉ để từ chối

~~~ts
// Trích method của một subclass: mã này không phải class hoàn chỉnh.
override async write(_document: DocumentRecord): Promise<void> {
  throw new Error("READ_ONLY_ARCHIVE");
}
~~~

Đây là một **đoạn trích method**, còn định nghĩa đầy đủ của **MutableDocumentStore** và **AuditArchiveStore** ở phần 6. Tên **ReadOnly** mô tả một khả năng đối lập với **Mutable**. Nếu lớp cha bảo đảm có thể ghi tài liệu hợp lệ, đây là dấu hiệu mạnh rằng quan hệ subtype **không đúng**.

### 4.2. Override no-op gây sai kết quả mà không báo lỗi

~~~ts
// Trích method, không phải class hoàn chỉnh hay code khuyến nghị.
// Nếu remove() hứa xóa tài liệu, no-op vi phạm postcondition.
override async remove(_id: string): Promise<void> {
  return;
}
~~~

No-op có thể nguy hiểm hơn throw: caller nhận Promise hoàn thành và tưởng dữ liệu đã được xóa. Tuy nhiên, **no-op không luôn sai**. Nếu hợp đồng quy định **remove(id)** là idempotent và tài liệu không tồn tại, no-op là hợp lý; nó chỉ đáng nghi khi **cố ý không thực hiện điều kiện sau được cam kết**.

### 4.3. Type check để né một subtype cụ thể

~~~ts
async function saveIfAllowed(
  store: MutableDocumentStore,
  document: DocumentRecord
): Promise<void> {
  if (store instanceof AuditArchiveStore) {
    throw new Error("CANNOT_SAVE_TO_ARCHIVE");
  }
  await store.write(document);
}
~~~

Khi caller phải biết **tên subclass để tránh gọi API của base class**, đó là tín hiệu quan hệ subtype đang hứa quá nhiều. Đưa nhiều nhánh **instanceof** vào các caller không sửa được mô hình; nó phát tán sự hiểu biết về ngoại lệ và tăng chi phí thay đổi.

### 4.4. Kế thừa chỉ để tái sử dụng helper

~~~ts
class LegacyJobBase {
  protected normalizeId(id: string): string {
    return id.trim().toUpperCase();
  }

  async schedule(): Promise<void> {
    // Logic của scheduler dùng database hoặc queue.
  }

  async cancel(): Promise<void> {
    // Logic hủy job.
  }
}

class PreviewOnlyJob extends LegacyJobBase {
  preview(rawId: string): string {
    return this.normalizeId(rawId);
  }
}
~~~

Nếu **PreviewOnlyJob** không phải một job có thể schedule/cancel, mà chỉ muốn dùng lại **normalizeId()**, kế thừa có thể biểu diễn sai năng lực. Tách **hàm thuần** hoặc dùng **collaborator** sẽ rõ hơn. Cần xác minh hợp đồng thực trước: nếu PreviewOnlyJob đúng là job, chỉ ít sử dụng lịch chạy trong một tình huống, không nên kết luận chỉ từ ví dụ.

## 5. Tình huống xuyên suốt: lưu trữ chỉ đọc kế thừa kho có thể sửa

Hệ thống quản lý tài liệu có hai loại nguồn:

1. **Kho làm việc:** nhân viên có thể đọc, ghi đè và xóa tài liệu theo quyền.
2. **Kho kiểm toán:** người có quyền chỉ được đọc tài liệu lịch sử; tài liệu không được sửa qua API này.

Hai nguồn **có chung khả năng đọc**, nhưng **không có chung khả năng ghi và xóa**. Một lớp cha mang tên **MutableDocumentStore** mô tả tập năng lực **đọc + ghi + xóa**. Việc ép kho kiểm toán làm subclass của nó là lựa chọn phải được kiểm chứng.

Để tránh nhầm lẫn trong ví dụ, giả định hợp đồng:

- **DocumentRecord** gồm ID không rỗng và body là chuỗi văn bản.
- **write(record)** là thao tác upsert trên một kho cho phép sửa; với đầu vào hợp lệ, khi lời gọi hoàn tất thành công, lần đọc tuần tự tiếp theo trả bản mới.
- **remove(id)** loại bản ghi nếu có; xóa một ID không có cũng được coi là hoàn thành hợp lệ.
- **read(id)** trả một bản sao giá trị hoặc **null**.
- Mọi ví dụ trong bộ nhớ không thực hiện phân quyền, kiểm toán thực, persistence hay chống ghi đồng thời trên database.

Đây là hợp đồng bài học, **không phải cam kết chung của mọi repository**. Trong sản phẩm thật cần xác định consistency, quyền người dùng, transaction và yêu cầu audit.

## 6. Trước refactoring: kiểu cha hứa năng lực mà lớp con từ chối

### 6.1. Lớp cha và một implementation chỉ đọc

~~~ts
type DocumentRecord = Readonly<{
  id: string;
  body: string;
}>;

abstract class MutableDocumentStore {
  abstract read(id: string): Promise<DocumentRecord | null>;
  abstract write(document: DocumentRecord): Promise<void>;
  abstract remove(id: string): Promise<void>;
}

class AuditArchiveStore extends MutableDocumentStore {
  constructor(
    private readonly archive: ReadonlyMap<string, DocumentRecord>
  ) {
    super();
  }

  override async read(id: string): Promise<DocumentRecord | null> {
    const record = this.archive.get(id);
    return record ? { ...record } : null;
  }

  override async write(_document: DocumentRecord): Promise<void> {
    throw new Error("READ_ONLY_ARCHIVE");
  }

  override async remove(_id: string): Promise<void> {
    throw new Error("READ_ONLY_ARCHIVE");
  }
}
~~~

Lớp **AuditArchiveStore** làm đúng nhiệm vụ **đọc archive**. Nhưng kiểu cha buộc nó công bố **write/remove** như những khả năng của kho mutable. Nó phải ném lỗi cho mọi lệnh ghi hợp lệ, bất kể ID hay nội dung.

**Chỗ sai không phải việc bảo vệ archive khỏi ghi.** Điều đó là một bất biến đúng. Chỗ sai nằm ở việc **mô tả một nguồn chỉ đọc như một loại nguồn có thể ghi**, khiến client dựa vào lời hứa không phù hợp.

### 6.2. Client hợp lệ theo kiểu cha gặp lỗi lúc chạy

~~~ts
class AutosaveDraft {
  constructor(private readonly store: MutableDocumentStore) {}

  async save(id: string, body: string): Promise<void> {
    await this.store.write({ id, body });
  }
}

const archivedRecords = new Map<string, DocumentRecord>([
  ["DOC-1", { id: "DOC-1", body: "Bản kiểm toán" }]
]);

const archive = new AuditArchiveStore(archivedRecords);
const autosave = new AutosaveDraft(archive); // TypeScript chấp nhận.

// Lệnh này ném READ_ONLY_ARCHIVE dù AutosaveDraft dùng đúng
// khả năng write() mà kiểu MutableDocumentStore quảng bá.
await autosave.save("DOC-2", "Bản nháp mới");
~~~

Đoạn này **cố ý thất bại** để mô tả vấn đề. Nếu khởi chạy như một test độc lập, cần bắt rejection thay vì để Promise rejection không được xử lý.

### 6.3. Dấu hiệu ở nơi sử dụng

Nếu mọi nơi nhận **MutableDocumentStore** đều phải thêm điều kiện:

~~~ts
if (store instanceof AuditArchiveStore) {
  // Bỏ qua autosave hoặc chuyển sang kho khác.
} else {
  await store.write({ id: "DOC-2", body: "Bản nháp" });
}
~~~

thì kiểu cha không còn tạo ra tính thay thế hữu ích. Consumer đang bị buộc hiểu **danh sách subtype đặc biệt** thay vì phụ thuộc một khả năng có hợp đồng rõ.

## 7. Chứng minh bằng một contract test trước khi sửa

Không nên chỉ trông vào việc code có **throw**. Hãy phát biểu **lời hứa của MutableDocumentStore** và kiểm tra implementation theo lời hứa ấy.

~~~ts
import assert from "node:assert/strict";

async function assertWriteContract(
  store: MutableDocumentStore
): Promise<void> {
  const document: DocumentRecord = {
    id: "DOC-TEST",
    body: "Nội dung mới"
  };

  await store.write(document);
  assert.deepEqual(await store.read(document.id), document);
}
~~~

Đây là test **cho một store trống hoặc fixture được cô lập**, không dùng chung với dữ liệu production. Một implementation thực sự hỗ trợ ghi phải đạt hợp đồng đã định nghĩa. Trong trường hợp Archive:

~~~ts
await assert.rejects(
  () => assertWriteContract(
    new AuditArchiveStore(new Map<string, DocumentRecord>())
  ),
  /READ_ONLY_ARCHIVE/
);
~~~

Assertion này **đặc trưng hóa hành vi sai của subtype đối với hợp đồng cha**. Nó không phải kỳ vọng mong muốn cho mọi implementation. Sau refactoring, ta sẽ không còn thử chạy write contract trên archive, bởi **archive không quảng bá khả năng ghi ngay từ đầu**.

### 7.1. Vì sao type-check vẫn xanh?

TypeScript kiểm tra **cấu trúc method và chữ ký kiểu**, không thể tự chứng minh toàn bộ điều kiện trước/sau của một lời gọi. Một method khai báo **Promise<void>** và luôn throw vẫn phù hợp chữ ký đó về mặt type system. Trách nhiệm đảm bảo hợp đồng hành vi thuộc thiết kế và test.

Lưu ý: TypeScript có các quy tắc riêng đối với **private/protected**, variance và structural typing. Vì vậy không nên rút gọn LSP thành “TypeScript cho gán là chắc chắn đúng”; ngược lại, không phải mọi lỗi subtype đều được compiler phát hiện.

### 7.2. Phân biệt lỗi hợp lệ và từ chối năng lực

Nếu **write()** có thể thất bại vì không đủ quyền actor, dữ liệu không hợp lệ, hết dung lượng hoặc xung đột version **theo hợp đồng đã được công bố**, subclass ném lỗi trong những điều kiện đó **không tự động vi phạm LSP**. Nhưng **AuditArchiveStore** ở đây không thể ghi **bất kỳ bản hợp lệ nào** bởi bản chất nó là read-only. Việc buộc nó mang kiểu mutable là dấu hiệu quan trọng hơn bản thân exception.

## 8. Xác định khả năng chung thật sự thay vì một lớp cha quá rộng

Hai loại kho cùng đọc được tài liệu. Chúng không cùng có quyền ghi/xóa. Ta có thể tách hợp đồng theo **khả năng (capability)**:

~~~ts
interface DocumentReader {
  read(id: string): Promise<DocumentRecord | null>;
}

interface DocumentWriter {
  write(document: DocumentRecord): Promise<void>;
}

interface DocumentRemover {
  remove(id: string): Promise<void>;
}

interface EditableDocumentStore
  extends DocumentReader, DocumentWriter, DocumentRemover {}
~~~

Tên và kích thước interface nên phản ánh cách người dùng **thực sự tiêu thụ chúng**:

- Một màn hình audit chỉ cần **DocumentReader**.
- Một tác vụ lưu bản nháp có thể chỉ cần **DocumentWriter**.
- Một chức năng sửa toàn diện có thể cần **EditableDocumentStore**.
- Không buộc nguồn audit phải hiện thực những method nó không hỗ trợ.

Đây là ứng dụng của **Interface Segregation Principle (ISP)**: client không phải phụ thuộc những method mình không cần, và implementation không phải khai báo khả năng mà nó không thể thực hiện đúng.

### 8.1. Không chia interface thành từng method theo phản xạ

Tách ba interface ở đây có cơ sở vì hệ thống có **các khả năng tồn tại độc lập**. Nếu mọi client và mọi implementation luôn cần một nhóm thao tác nhất quán, tách ra hàng chục interface một-method có thể gây **Speculative Generality**. Hãy dựa vào **biến thể và use case có thật**, không phải khẩu hiệu “interface càng nhỏ càng tốt”.

### 8.2. Capability là hợp đồng, không chỉ nhãn

**DocumentWriter** phải nêu rõ semantics của **write**: tạo mới, ghi đè hay upsert; khi nào resolve, khi nào reject; điều gì xảy ra với retry và cạnh tranh. Một interface chỉ khai báo tên method nhưng không có hợp đồng hành vi vẫn có thể gây hiểu lầm ở runtime.

## 9. Sau refactoring: archive chỉ quảng bá hành vi đọc

### 9.1. Reader cho archive

~~~ts
class AuditArchiveReader implements DocumentReader {
  private readonly records: ReadonlyMap<string, DocumentRecord>;

  constructor(source: ReadonlyMap<string, DocumentRecord>) {
    this.records = new Map<string, DocumentRecord>(
      Array.from(
        source,
        ([id, document]): [string, DocumentRecord] =>
          [id, { ...document }]
      )
    );
  }

  async read(id: string): Promise<DocumentRecord | null> {
    const document = this.records.get(id);
    return document ? { ...document } : null;
  }
}
~~~

Implementation này **không có write/remove**. Nó sao chép dữ liệu vào khi tạo và khi trả về, nên caller không thể thay đổi bản ghi của reader chỉ bằng sửa tham chiếu được trả ra. Vì **DocumentRecord** chỉ có chuỗi primitive, bản sao nông là đủ trong ví dụ; với dữ liệu lồng nhau, cần mô hình bất biến hoặc copy thích hợp.

**ReadonlyMap** trong TypeScript hạn chế API theo kiểu, không có nghĩa dữ liệu nguồn thật không thể thay đổi ở runtime. Bản sao trong constructor giúp minh họa quyền sở hữu nội bộ, nhưng không phải cơ chế lưu trữ audit bền vững. Quyền sửa trên database/file cần được kiểm soát ở tầng hạ tầng.

### 9.2. Store cho phép sửa

~~~ts
function assertValidDocument(document: DocumentRecord): void {
  if (
    typeof document.id !== "string" ||
    !/^[A-Z0-9-]{1,32}$/.test(document.id) ||
    typeof document.body !== "string"
  ) {
    throw new Error("INVALID_DOCUMENT");
  }
}

class InMemoryEditableDocumentStore implements EditableDocumentStore {
  private readonly documents = new Map<string, DocumentRecord>();

  async read(id: string): Promise<DocumentRecord | null> {
    const found = this.documents.get(id);
    return found ? { ...found } : null;
  }

  async write(document: DocumentRecord): Promise<void> {
    assertValidDocument(document);
    this.documents.set(document.id, { ...document });
  }

  async remove(id: string): Promise<void> {
    this.documents.delete(id);
  }
}
~~~

Hợp đồng **EditableDocumentStore** được thực hiện đầy đủ. Một tác vụ chỉ đọc không cần biết implementation có thể ghi hay không; một tác vụ ghi không nhận nhầm archive qua cùng một kiểu.

### 9.3. Client nhận đúng khả năng mình thực sự cần

~~~ts
class DocumentViewer {
  constructor(private readonly reader: DocumentReader) {}

  async view(id: string): Promise<DocumentRecord | null> {
    return this.reader.read(id);
  }
}

class DocumentSaver {
  constructor(private readonly writer: DocumentWriter) {}

  async save(id: string, body: string): Promise<void> {
    await this.writer.write({ id, body });
  }
}

const archiveReader: DocumentReader = new AuditArchiveReader(
  new Map([["DOC-1", { id: "DOC-1", body: "Hồ sơ đã chốt" }]])
);

const editableStore = new InMemoryEditableDocumentStore();

const viewer = new DocumentViewer(archiveReader);
const saver = new DocumentSaver(editableStore);

await saver.save("DOC-2", "Bản nháp");
const draft = await new DocumentViewer(editableStore).view("DOC-2");
const archived = await viewer.view("DOC-1");
~~~

**DocumentViewer** cộng tác qua khả năng đọc; **DocumentSaver** cộng tác qua khả năng ghi. Không lớp nào phải hỏi **instanceof AuditArchiveStore**. Khi cố gán **DocumentReader** vào nơi yêu cầu **DocumentWriter**, TypeScript không chấp nhận vì hợp đồng đọc không có method **write**; điều đó tránh một nhóm lỗi ngay tại thời điểm biên dịch.

### 9.4. Điều thiết kế mới giải quyết, và điều chưa giải quyết

Thiết kế mới làm rõ **năng lực và trách nhiệm**. Nó **không tự giải quyết**:

- Xác thực người dùng nào được quyền gọi DocumentSaver.
- Ghi cùng một ID từ nhiều process có cần transaction hoặc version không.
- Lưu audit bất biến ở tầng file/database hay chống thao túng lịch sử.
- Recovery khi network hoặc persistence thất bại.
- Chính sách archive version và thời gian lưu trữ.

Những vấn đề ấy thuộc các ranh giới khác và cần test phù hợp. Không nên lấy lợi ích của **capability typing** để tuyên bố hệ thống an toàn tuyệt đối.

## 10. Test sau refactoring: contract được chọn theo năng lực

### 10.1. Contract test cho khả năng ghi

~~~ts
async function assertEditableContract(
  makeStore: () => EditableDocumentStore
): Promise<void> {
  const store = makeStore();
  const first: DocumentRecord = { id: "DOC-1", body: "Một" };
  const replacement: DocumentRecord = { id: "DOC-1", body: "Hai" };

  await store.write(first);
  assert.deepEqual(await store.read("DOC-1"), first);

  await store.write(replacement);
  assert.deepEqual(await store.read("DOC-1"), replacement);

  await store.remove("DOC-1");
  assert.equal(await store.read("DOC-1"), null);
}

await assertEditableContract(
  () => new InMemoryEditableDocumentStore()
);
~~~

Đây là **contract test của các implementation hứa hỗ trợ ghi/xóa**, chạy trên fixture riêng. Không đưa **AuditArchiveReader** vào danh sách implementation của EditableDocumentStore. Với database thật, test thêm rollback, concurrency và xóa trong các trạng thái hợp lệ.

### 10.2. Contract test cho khả năng đọc

~~~ts
const sample: DocumentRecord = { id: "DOC-1", body: "Hồ sơ" };
const archiveForTest = new AuditArchiveReader(
  new Map([["DOC-1", sample]])
);

assert.deepEqual(await archiveForTest.read("DOC-1"), sample);
assert.equal(await archiveForTest.read("DOC-NOT-FOUND"), null);

const readCopy = await archiveForTest.read("DOC-1");
assert.notEqual(readCopy, sample);
~~~

Test reader chỉ yêu cầu những hành vi **reader thực sự công bố**. Nếu một adapter đọc từ search index có độ trễ đồng bộ, cần mô tả điều đó trong contract; test không nên mặc định read-after-write nếu nguồn chỉ cung cấp eventual consistency.

### 10.3. Test từ phía consumer

~~~ts
const writePort: DocumentWriter = new InMemoryEditableDocumentStore();
const readPort: DocumentReader = archiveForTest;

await new DocumentSaver(writePort).save("DOC-3", "Dữ liệu");
assert.deepEqual(
  await new DocumentViewer(readPort).view("DOC-1"),
  sample
);
~~~

Điều quan trọng không phải số class, mà là consumer **không cần biết loại subtype để điều chỉnh hành vi**. Một thành phần chỉ đọc có thể nhận nhiều implementation reader; một thành phần lưu có hợp đồng rõ và không nhận nhầm nguồn read-only.

## 11. Dùng composition khi lớp con chỉ muốn tái sử dụng một phần code

Trong nhiều trường hợp, subclass kế thừa chỉ để dùng một helper **validate**, **normalize**, **format** hoặc **retry**, nhưng vô tình nhận các method lifecycle không liên quan. Thay vì **extends**, có thể dùng:

- Một **hàm thuần** nếu helper không mang state.
- Một **value object** sở hữu phép biến đổi có bất biến.
- Một **collaborator** được inject nếu có chính sách hoặc nguồn lực riêng.
- Một **decorator** nếu muốn bổ sung hành vi quanh một interface có nghĩa.

### 11.1. Ví dụ: tách helper định danh khỏi JobBase

~~~ts
function normalizeJobId(raw: string): string {
  const normalized = raw.trim().toUpperCase();
  if (!/^[A-Z0-9-]+$/.test(normalized)) {
    throw new Error("INVALID_JOB_ID");
  }
  return normalized;
}

class PreviewJob {
  previewId(raw: string): string {
    return normalizeJobId(raw);
  }
}

class ScheduledJob {
  constructor(private readonly scheduler: JobScheduler) {}

  async schedule(rawId: string): Promise<void> {
    await this.scheduler.enqueue(normalizeJobId(rawId));
  }
}

interface JobScheduler {
  enqueue(id: string): Promise<void>;
}
~~~

Trong phiên bản này, **PreviewJob không nhận nhầm khả năng schedule/cancel**. Các class chỉ chia sẻ quy tắc normalize thật sự chung. Nếu hai loại job có chính sách ID khác nhau, cũng không nên gom helper theo DRY chỉ vì code hôm nay giống nhau.

### 11.2. Composition vẫn có thể bị lạm dụng

Một lớp **DocumentManager** inject năm collaborator nhưng mọi method chỉ forward không có ranh giới sẽ trở thành **Middle Man**. Composition là **cơ chế tổ chức**, không bảo đảm trách nhiệm đúng. Hãy kiểm tra class còn lại có hợp đồng và lý do thay đổi thực hay không.

### 11.3. Ưu tiên capability over concrete type

Thay vì constructor nhận một class lớn rồi hy vọng chỉ dùng đúng hai method, có thể nhận **interface nhỏ diễn đạt nhu cầu hiện tại**. Điều này còn giúp unit test chỉ mock được hành vi có liên quan, không phải giả lập các method không có ý nghĩa.

## 12. Tách interface và tách superclass không hoàn toàn giống nhau

**Extract Interface** công bố một hợp đồng được nhiều implementation hỗ trợ, thường không mang code hoặc state cụ thể. **Extract Superclass** tạo một lớp cha mới cho các phần chung thực sự có thể **tái sử dụng code và invariant**. Hai kỹ thuật giải quyết những vấn đề khác nhau.

| Câu hỏi | Extract Interface | Extract Superclass |
| --- | --- | --- |
| Cần công bố cùng khả năng cho các consumer? | Phù hợp | Có thể, nhưng dễ gắn với implementation |
| Cần chia sẻ thuật toán/invariant có state? | Interface không làm việc đó | Có thể hợp lý nếu mọi subtype tuân hợp đồng |
| Các loại thực thể không có quan hệ is-a mạnh? | Thường thuận tiện | Dễ tạo kế thừa sai |
| Có nhiều implementation khác nguồn/hạ tầng? | Phù hợp cho adapter/port | Kế thừa hạ tầng cụ thể thường khó đổi |
| Lớp con phải bỏ một số method? | Nên tách khả năng | Cần xem lại superclass đã gom quá rộng chưa |

Trong ví dụ audit archive, **DocumentReader** là giao diện chung tự nhiên. Không cần dựng **BaseDocumentStore** chỉ để lưu một method read không có logic tái sử dụng, trừ khi thực sự có thuật toán chung và invariant chung.

### 12.1. Vì sao không chỉ đưa write/remove xuống subclass?

Nếu **MutableDocumentStore** hiện đã được dùng làm cha của nhiều nguồn read-only, có thể tạo **DocumentReader** làm superinterface chung rồi **đẩy write/remove xuống một nhánh editable**. Điều này tương đương cải tổ hierarchy theo năng lực. Điểm quyết định là **kiểu được consumer nhận không còn hứa những khả năng không tồn tại**.

### 12.2. Tránh inheritance chỉ để reuse constructor

Nếu hai adapter đều cần **logger**, **clock** hoặc một cấu hình kết nối giống nhau, một superclass stateful có thể làm chúng phụ thuộc cấu trúc và lifecycle của nhau. Có thể inject các collaborator chung; chỉ dùng base class khi có **một abstraction đúng và hành vi thực sự chia sẻ**.

## 13. Khi nào kế thừa vẫn là lựa chọn tốt?

Không phải mọi quan hệ **extends** đều đáng xóa. Inheritance có thể phù hợp khi:

1. Subclass **thực sự là một loại** của base theo nghĩa nghiệp vụ, không chỉ có vài field giống nhau.
2. Tất cả public methods của base **có ý nghĩa và hợp lệ** với mọi subtype.
3. Các override vẫn giữ điều kiện trước/sau, bất biến và hợp đồng lỗi của base.
4. Base mang **quy tắc chung ổn định**, subtype chỉ thay thế đúng điểm mở rộng đã được thiết kế.
5. Client có thể dùng subtype mà **không phải kiểm tra subtype đặc biệt**.
6. Hướng phụ thuộc và coupling vào protected state vẫn được quản lý.

### 13.1. Một Template Method có hợp đồng hợp lệ

~~~ts
type Report = Readonly<{ title: string; lines: readonly string[] }>;

abstract class ReportFormatter {
  format(report: Report): string {
    if (!report.title.trim()) throw new Error("INVALID_TITLE");
    return this.formatBody(report);
  }

  protected abstract formatBody(report: Report): string;
}

class PlainTextReportFormatter extends ReportFormatter {
  protected override formatBody(report: Report): string {
    return [report.title, ...report.lines].join("\n");
  }
}

class CsvReportFormatter extends ReportFormatter {
  protected override formatBody(report: Report): string {
    const rows = [report.title, ...report.lines];
    return rows
      .map(row => '"' + row.replace(/"/g, '""') + '"')
      .join("\n");
  }
}
~~~

Đây là ví dụ tối giản về **Template Method**. Cả hai subclass đều thực hiện **format(report)**, nhận chung validation tiêu đề và trả chuỗi theo định dạng tương ứng. Không có subtype nào buộc phải từ chối format. Trong thực tế, quy tắc CSV, encoding và phòng chống CSV injection cần được xác định theo contract đầu ra; đoạn mã chỉ minh họa ranh giới kế thừa.

### 13.2. Override khác kết quả vẫn có thể đúng

**PlainTextReportFormatter** và **CsvReportFormatter** trả nội dung khác vì đó là mục đích của subtype. Hợp đồng base ở đây **không hứa cùng một định dạng**, mà hứa tạo văn bản báo cáo từ đầu vào hợp lệ. Nếu caller thực sự yêu cầu CSV, nên phụ thuộc vào khả năng/format cụ thể thay vì giả định mọi formatter trả CSV.

### 13.3. Kế thừa trong framework có extension point rõ

Một framework có abstract hook **onRequest()** được công bố và test theo hợp đồng có thể là kế thừa hợp lệ. Subclass không sử dụng mọi hook optional không nhất thiết có smell. Hãy xem hook nào là **bắt buộc**, hook nào có default no-op đã được thiết kế để không phá điều kiện sau, và framework có cam kết gì khi upgrade.

## 14. Không phải mọi exception hoặc no-op là Refused Bequest

Khi phân tích một override, cần xem **hợp đồng gốc**, không chỉ cú pháp.

| Tình huống | Có khả năng là Refused Bequest? | Lý do |
| --- | --- | --- |
| Lớp cha hứa ghi được mọi document hợp lệ, subclass luôn throw **UNSUPPORTED** | **Có, mạnh** | Subclass từ chối năng lực được hứa |
| Lớp cha cho phép từ chối khi actor không đủ quyền, subclass báo **FORBIDDEN** đúng policy | Không nhất thiết | Lỗi phù hợp hợp đồng bảo mật |
| **remove(id)** trên ID không tồn tại trả thành công | Không nhất thiết | Có thể là idempotent delete được định nghĩa |
| Subclass override method tạo CSV thay vì text khác, vẫn đúng format contract | Không | Khác implementation nhưng giữ bảo đảm |
| Method base là optional hook, default no-op đã được công bố | Không nhất thiết | No-op có thể chính là semantics của hook |
| Subclass phải override mười method thành no-op vì nhiệm vụ không có những giai đoạn ấy | **Đáng nghi** | Hierarchy có thể quá rộng hoặc phân loại sai |
| Subclass kế thừa một method không được gọi trong use case này nhưng vẫn hoạt động đúng | Không đủ bằng chứng | Chưa có từ chối hợp đồng |

Nếu hợp đồng base **công khai** cho phép **READ_ONLY** là một trạng thái và mọi client đều phải xử lý **UnsupportedOperation** như kết quả hợp lệ, subtype chỉ đọc có thể **không vi phạm hợp đồng kỹ thuật**. Tuy nhiên API đó vẫn có thể quá rộng và ép client xử lý những khả năng không tồn tại. Khi ấy **ISP/capability design** có thể tốt hơn, nhưng không nên gắn nhãn “vi phạm LSP chắc chắn” mà không đọc hợp đồng.

## 15. Những mùi thiết kế đi cùng Refused Bequest

### 15.1. Các flag tắt hành vi của base

~~~ts
abstract class BaseProcess {
  constructor(protected readonly canRetry: boolean) {}

  async retry(): Promise<void> {
    if (!this.canRetry) throw new Error("RETRY_NOT_SUPPORTED");
  }
}
~~~

Một flag có thể hợp lý nếu nó là **một trạng thái được tài liệu hóa**. Nhưng nếu mọi subclass read-only phải truyền false, mọi batch subclass phải truyền true và client liên tục kiểm tra flag trước khi gọi, base có thể đang gom những khả năng độc lập cần được tách.

### 15.2. Lớp con sửa protected state để vô hiệu hóa base

Nếu **ReadOnlyArchiveStore** kế thừa **protected dirtyFlag**, **protected commandQueue** rồi phải luôn xóa queue để ngăn write, nó đang phụ thuộc chặt vào implementation cha. Mỗi lần base đổi cơ chế lưu, subclass có nguy cơ vỡ. Đây là giao điểm với **Inappropriate Intimacy**, không chỉ vấn đề API.

### 15.3. Method ẩn bằng cast và kiểm tra instanceof

Code kiểu **(store as EditableDocumentStore).write(...)** không biến một reader thành writer. Nếu hệ thống phải dùng cast, **instanceof** và comment “đừng gọi hàm này với subclass X”, kiểu dữ liệu đang không phản ánh đúng năng lực và cần xem lại ranh giới.

### 15.4. Override quá nhiều method để “không làm gì”

Một **CsvPreviewExporter** kế thừa **FullPublishingWorkflow** rồi override **publish**, **rollback**, **schedule** thành no-op thường cho thấy nó không phải một publishing workflow đầy đủ. Có thể tách **preview renderer** khỏi **publishing use case**, giữ phần định dạng chung nếu thật sự cùng chính sách.

## 16. Quy trình refactoring từng bước

### Bước 1. Nêu hành vi bị từ chối bằng một tình huống cụ thể

Ví dụ: “Autosave nhận AuditArchiveStore như MutableDocumentStore, gọi write() hợp lệ nhưng nhận READ_ONLY_ARCHIVE”. Câu này cho thấy **kỳ vọng của client nào** bị phá, thay vì chỉ nói “có override throw”.

### Bước 2. Viết hợp đồng của kiểu cha

Liệt kê các operation, đầu vào hợp lệ, hậu điều kiện, lỗi và trạng thái được phép. Kiểm tra chúng được mô tả ở interface, tài liệu, test hay chỉ là giả định. Nếu contract mơ hồ, xác minh với domain owner trước.

### Bước 3. Lập bản đồ subclass và caller

Tìm subtype nào từ chối method, subtype nào chỉ cần một phần, caller nào nhận base class, nơi dùng **instanceof/type guard**, nơi dependency injection tạo đối tượng và API package nào được export.

### Bước 4. Bảo vệ hành vi được chấp nhận bằng test

Tạo characterization test cho code cũ, contract test cho năng lực cần giữ và test cho nghiệp vụ chỉ đọc/ghi. Nếu code cũ có bug, ghi lại nguyên nhân rồi đặt test đích riêng; không đóng đinh bug như hành vi hợp lệ.

### Bước 5. Chọn abstraction nhỏ nhất thể hiện năng lực thật

Nếu hai nguồn cùng **read**, dùng **DocumentReader**. Nếu chỉ một nguồn **write**, chỉ cho nó implement **DocumentWriter**. Nếu có thuật toán chung stateful và đúng với mọi subtype, cân nhắc superclass hẹp hơn. Nếu chỉ cần dùng helper, chuyển sang function/composition.

### Bước 6. Chuyển client từ kiểu cha rộng sang capability cần dùng

Đổi constructor của **DocumentViewer** sang **DocumentReader**, **DocumentSaver** sang **DocumentWriter**. Tránh sửa một lúc toàn bộ hệ thống khi có nhiều consumer, đặc biệt các consumer ngoài package hoặc ở DI container.

### Bước 7. Chỉ loại bỏ hierarchy cũ khi tương thích được bảo vệ

Nếu **MutableDocumentStore** là API public, cần kế hoạch deprecation/versioning hoặc adapter có giới hạn. Không thay thẳng một tên class rồi phá mọi dependency đang dùng. Kiểm tra serializer, ORM, mocking framework và reflection nếu liên quan.

### Bước 8. Kiểm tra các bất biến ngoài type system

Ghi ở database cần version, transaction, authorization hoặc idempotency theo nghiệp vụ. Read-only ở type system không phải chính sách quyền truy cập runtime. Kiểm tra integration test và nguồn lưu thật khi di chuyển adapter.

### Bước 9. Đo lại khả năng bảo trì

Một use case mới chỉ đọc audit có phải tạo implementation giả cho write/remove không? Một thay đổi chính sách ghi có làm archive phải sửa không? Có ít nhánh subtype đặc biệt hơn không? Những câu hỏi này là thước đo tốt hơn việc đơn thuần giảm số dòng.

## 17. Các kỹ thuật refactoring nên lựa chọn thế nào?

| Kỹ thuật | Khi nào nên dùng | Cảnh báo |
| --- | --- | --- |
| **Replace Inheritance with Delegation/Composition** | Subclass chủ yếu muốn tái sử dụng một phần helper/behavior của parent | Không tạo collaborator chỉ forwarding vô nghĩa |
| **Extract Interface** | Có năng lực chung thật sự như DocumentReader | Interface phải có contract rõ, không chỉ chữ ký |
| **Extract Superclass** | Nhiều subtype thực sự chia sẻ invariant hoặc template algorithm | Đừng đưa các operation không có ở mọi subtype lên cha |
| **Push Down Method/Field** | Một method/field chỉ hợp lý với một nhánh con | Kiểm tra caller public và khả năng thay thế |
| **Collapse Hierarchy** | Phân cấp không còn mang abstraction độc lập | Cẩn thận framework extension point và public API |
| **Move Method/Function** | Hành vi thuộc một object/policy khác | Không kéo DB/HTTP vào domain chỉ để tránh inheritance |
| **Introduce Parameter Object/Value Object** | Dữ liệu có ngữ nghĩa riêng, ví dụ Money/DocumentId | Không bọc mọi primitive nếu không có quy tắc |
| **Giữ inheritance** | Subtype thật sự có thể thay thế base và template chung có giá trị | Kiểm tra contract, override, protected coupling |

Không có một công thức “luôn dùng composition”. Cách tốt nhất là **khả năng của kiểu công bố đúng điều client cần, còn implementation có thể đổi mà không buộc client sửa ngoài lý do chính đáng**.

### 17.1. Cẩn trọng với việc di chuyển nhầm trách nhiệm

Nếu tách **DocumentReader** rồi chuyển cả authorization, audit, retry HTTP và SQL vào một domain entity, ta có thể sửa Refused Bequest nhưng tạo **Large Class** hoặc **Misplaced Behavior**. Capability ở tầng domain/application nên được hiện thực bởi adapter có trách nhiệm phù hợp; ranh giới giữa các tầng vẫn cần được giữ.

## 18. Tương thích API và di trú dữ liệu

Việc xóa subclass hoặc thay đổi base class có thể ảnh hưởng:

- **Public API của package:** các module khác đang import **MutableDocumentStore**.
- **Dependency injection:** binding cũ inject archive vào nơi yêu cầu mutable store.
- **Serialization/ORM:** discriminator, class metadata hoặc cách hydrate object từ database.
- **Database records:** dữ liệu cũ có loại lưu trữ ghi trong một cột **storeType**.
- **Reflection/plugins:** extension ngoài dựa trên tên class hoặc constructor cũ.
- **Test fixtures:** mock theo base class rộng có thể cần tách.

### 18.1. Một lộ trình an toàn cho API public

1. Công bố **DocumentReader** và **DocumentWriter** với contract cụ thể.
2. Chuyển các API mới dùng các capability này thay vì nhận base class rộng.
3. Giữ một **adapter/deprecation layer** cho consumer cũ trong khoảng thời gian cần thiết, nhưng không tự ý tuyên bố archive có write.
4. Theo dõi consumer thật và cung cấp migration guide về chữ ký, lỗi, DI config.
5. Gỡ quan hệ kế thừa sai ở phiên bản cho phép breaking change, hoặc sớm hơn nếu không có public consumer và test đủ.

Một wrapper tương thích có thể chỉ forward nhưng vẫn có giá trị **compatibility**. Đừng mắc thêm smell **Middle Man** theo lối máy móc khi wrapper bảo vệ nghĩa vụ API thật.

### 18.2. Adapter không được che giấu sai hợp đồng

Giữ **LegacyMutableArchiveAdapter** rồi silently ignore write để vừa type-check vừa không throw **không phải migration an toàn**: caller có thể tin đã lưu thành công. Nếu cần cung cấp một API cũ, hãy ghi rõ unsupported behavior, giới hạn người dùng và kế hoạch loại bỏ, đồng thời ưu tiên không cho archive được inject vào nơi yêu cầu write.

### 18.3. Dữ liệu cũ không tự trở nên hợp lệ khi đổi class

Đổi từ inheritance sang interface không chỉnh được những bản ghi đã lưu sai trạng thái hoặc thiếu version. Nếu ORM dùng discriminator, cần mapping/restore được kiểm chứng. Đây là công việc persistence riêng và phải tránh làm thay đổi nghiệp vụ không chủ ý trong cùng refactor.

## 19. Lưu ý về concurrency, bất biến và quyền truy cập

Ví dụ **InMemoryEditableDocumentStore** có Map nội bộ, cho kết quả đúng trong các lần gọi tuần tự. Nhưng nếu có **hai instance** cùng nạp một bản ghi từ database, cả hai cùng viết từ snapshot cũ, chúng có thể gây **lost update**. Tách **DocumentReader/Writer** không cung cấp concurrency control.

### 19.1. Quyền ghi ở biên runtime

Một biến TypeScript được gán kiểu **DocumentReader** không có method **write** tại compile-time. Tuy nhiên implementation thật có thể vẫn hỗ trợ write khi được truy cập qua một reference khác. Người dùng không được phép sửa archive cần được bảo vệ bằng **authorization, database permission và audit** thích hợp, không dựa vào tên interface.

### 19.2. Khi cần optimistic locking

Một repository thực có thể cung cấp **write(document, expectedVersion)** với hợp đồng rõ về xung đột, hoặc dùng transaction. Đừng thêm cờ **isReadOnly** rồi dùng nó thay cho transaction/version; đó là hai vấn đề khác nhau.

### 19.3. Audit archive thường có trách nhiệm đặc biệt

Một kho kiểm toán có thể cần bảo đảm **append-only, retention, checksum, quyền truy cập, tính toàn vẹn hoặc tính chống sửa**. Nó có thể có một API riêng **appendAuditEvent()**, nhưng đó không đồng nghĩa nó là **DocumentWriter** cho phép upsert tùy ý. Hãy đặt tên theo chính xác quyền và invariant thay vì tái sử dụng nhầm method **write**.

### 19.4. Type design là một lớp bảo vệ, không phải tất cả

Hợp đồng nhỏ giúp **ngăn injection sai ngay ở build-time**. Việc ghi đúng và nhất quán vẫn cần validation, phân quyền và database transaction nếu nghiệp vụ đòi hỏi. Đánh giá Refused Bequest tập trung vào **mô hình năng lực và substitutability**, không hứa giải quyết mọi rủi ro vận hành.

## 20. Quan sát và chỉ số dùng để đánh giá

| Tín hiệu | Giúp đặt câu hỏi gì? | Giới hạn |
| --- | --- | --- |
| Số override chỉ throw/no-op | Có subtype bị ép nhận method không phù hợp? | Exception/no-op có thể hợp lệ nếu contract cho phép |
| Số method base không có ý nghĩa với subclass | Parent có đang quá rộng không? | Không dùng trong một use case chưa đủ chứng minh |
| Số **instanceof/type guard** ở caller | Client có phải né subtype đặc biệt không? | Một số type guard là phân loại nghiệp vụ hợp lệ |
| Số tham số/flag **supportsX**, **isReadOnly** | Hệ thống có đang bù cho kiểu sai bằng cờ không? | Capability động có thể là yêu cầu thật |
| Số thay đổi ở subclass khi base đổi | Có coupling qua inheritance không? | Thay contract base hợp lệ có thể cần cập nhật |
| Số test cần stub operation không dùng | Interface/abstract class có quá rộng không? | Test double có thể được dựng tiện lợi theo framework |
| Số sự cố UnsupportedOperation ở production | Caller có dựa vào hợp đồng sai không? | Lỗi còn có thể do quyền hoặc dữ liệu không hợp lệ |
| Thời gian onboarding và hiểu hierarchy | Người mới có tìm đúng năng lực của object không? | Phụ thuộc IDE và kinh nghiệm nhóm |
| Tỉ lệ test contract đạt theo từng capability | Subtype có thực hiện lời hứa không? | Test chưa thể bao phủ mọi lịch thực thi |

Không có ngưỡng “hơn hai method không dùng là Refused Bequest” hoặc “mọi subclass có throw đều sai”. Đo lường là công cụ **ưu tiên điều tra**, không thay thế phân tích ngữ nghĩa.

### 20.1. Xem lịch sử thay đổi trước khi xóa inheritance

Nếu **AuditArchiveStore** luôn phải sửa khi **MutableDocumentStore** bổ sung một method ghi mới, trong khi nghiệp vụ archive không đổi, đó là bằng chứng thực về coupling sai. Nếu các subclass cùng sửa vì một invariant chung thực sự, thay đổi đồng thời có thể hoàn toàn chính đáng.

### 20.2. Một thí nghiệm thiết kế nhỏ

Hãy thử thêm một use case **PreviewDocument** chỉ đọc. Với hierarchy cũ, người viết có bị buộc nhận MutableDocumentStore và hiểu write/remove không? Với các capability mới, use case có nhận **DocumentReader** ngay và test bằng một fake chỉ có read được không? Đây là phép kiểm tra thực tế về độ rõ hợp đồng.

## 21. Liên hệ với những code smell trong học phần

| Code smell | Liên hệ với Refused Bequest | Kiểm chứng trước khi sửa |
| --- | --- | --- |
| **Long Method** | Base có một workflow dài chứa nhiều nhánh chỉ một số subtype dùng | Có thể tách trách nhiệm hoặc các bước bắt buộc/optional đúng contract không? |
| **Large Class** | Superclass gom nhiều năng lực không liên quan, subclass chỉ dùng một nhóm nhỏ | Có những lý do thay đổi độc lập cần tách capability không? |
| **Duplicate Code** | Các subclass copy logic để né hành vi chung không phù hợp của cha | Đoạn nào thật sự cùng tri thức nghiệp vụ và invariant? |
| **Feature Envy** | Subclass phải đọc nhiều protected state của parent và điều chỉnh logic | Có đang phụ thuộc chi tiết nội bộ thay vì contract có nghĩa không? |
| **Shotgun Surgery** | Thêm method vào base buộc nhiều subclass override throw/no-op | Có nên đẩy operation xuống nhánh có capability thật không? |

Refused Bequest cũng liên quan **Inappropriate Intimacy**, **Speculative Generality**, **Middle Man** và **Data Class**. Nhưng không nên sửa một smell bằng cách sinh ra một lớp **UniversalRepositoryManager** mới chỉ forward mọi thao tác hoặc di chuyển code không thuộc trách nhiệm của đối tượng.

### 21.1. Phân biệt trùng lặp cú pháp với cùng trách nhiệm

Hai subclass có thể có cùng đoạn normalize ID nhưng chính sách nghiệp vụ của chúng độc lập. Đừng ép chúng vào một base class đầy các method không liên quan chỉ vì muốn áp **DRY**. Nếu thực sự có một chuẩn định danh chung do cùng chủ sở hữu quyết định, có thể dùng một hàm hoặc value object chia sẻ nhỏ.

### 21.2. Refused Bequest không phải là mọi vấn đề của inheritance

Một hierarchy vẫn có thể tuân LSP nhưng khó bảo trì vì quá sâu, nhiều override hoặc protected state. Những rủi ro ấy cần được xem riêng. Ngược lại, một subclass luôn throw một method quan trọng là tín hiệu mạnh dù hierarchy chỉ có một tầng.

## 22. Hiểu lầm thường gặp

**“Subclasses không gọi hết method của cha tức là Refused Bequest.”** Không đúng. Một class có thể chưa sử dụng mọi khả năng trong một luồng nhưng vẫn hoàn toàn thay thế được cha khi caller cần.

**“Override throw là chắc chắn vi phạm LSP.”** Không luôn. Nếu base contract cho phép lỗi đó với điều kiện hiện tại, throw có thể đúng. Phải đối chiếu đầu vào hợp lệ, hậu điều kiện và error contract.

**“Kế thừa luôn xấu, composition luôn tốt.”** Không đúng. Inheritance có giá trị khi subtype thật sự tuân cùng hợp đồng và dùng chung invariant/template có ý nghĩa. Composition cũng có thể tạo Middle Man hoặc coupling không rõ.

**“Chỉ cần đổi tên MutableDocumentStore thành DocumentStore.”** Không đủ. Nếu kiểu mới vẫn hứa **write/remove** mà archive luôn từ chối, vấn đề semantic không đổi.

**“Thêm supportsWrite() là sửa được thiết kế.”** Chưa chắc. Nếu mọi client vẫn phải kiểm tra flag trước khi gọi, hợp đồng rộng còn đó. Flag có thể hợp lệ với capability động, nhưng hãy xem liệu phân tách interface có diễn đạt năng lực rõ hơn không.

**“Cứ ném UNSUPPORTED cho method không dùng là an toàn.”** Chưa đủ. Caller nhận kiểu cha có thể dựa vào method đó; no-op và exception không mong đợi đều có thể phá luồng nghiệp vụ.

**“TypeScript nhận subtype nên đảm bảo có thể thay thế.”** Không. Kiểu tĩnh không chứng minh mọi điều kiện trước/sau và tác dụng phụ runtime.

**“Tách interface rồi thì archive không thể bị sửa.”** Không tự động. Quyền runtime, database, hệ thống file và adapter vẫn phải bảo vệ việc ghi.

**“Bỏ superclass sẽ tự sửa concurrency.”** Không. Hai worker ghi cùng tài liệu vẫn cần optimistic locking, transaction và chính sách retry nếu dữ liệu có tính cạnh tranh.

**“Mỗi interface chỉ được có một method.”** Không có quy tắc ấy. Phạm vi interface nên theo những năng lực thật sự được consumer yêu cầu và implementation có thể cam kết.

## 23. Bài tập tình huống và hướng phân tích

### Bài 1. Lớp con từ chối thao tác được thừa hưởng

Một **ArchiveRepository extends CRUDRepository** nhưng override **create**, **update**, **delete** đều ném **READ_ONLY**. Phần mềm báo cáo chỉ cần **findById**.

**Gợi ý:** Đây là ứng viên mạnh của Refused Bequest. Tách **ReadRepository** cho báo cáo và các capability ghi cho repository editable; chỉ giữ method được mọi subtype hỗ trợ đúng contract. Kiểm tra public API và quyền truy cập thực.

### Bài 2. Override method thành no-op

Lớp cha hứa **remove(id)** làm tài liệu không còn truy xuất được sau khi lệnh hoàn thành. Subclass override trả thành công nhưng không làm gì.

**Gợi ý:** No-op làm yếu hậu điều kiện; caller có thể tin đã xóa dữ liệu. Nếu yêu cầu là không cho xóa, không nên công bố khả năng xóa qua kiểu cha này. Phân biệt với xóa một ID vốn không tồn tại khi hợp đồng xóa là idempotent.

### Bài 3. Lớp con chưa dùng một method của cha

**CsvReportFormatter** kế thừa **format(report)** và **formatHeader(report)**, nhưng một use case chỉ gọi **format()**. Cả hai method vẫn hoạt động đúng theo contract.

**Gợi ý:** Không đủ bằng chứng Refused Bequest. Việc một caller không dùng hết API không có nghĩa subtype từ chối hành vi. Kiểm tra ý nghĩa của method và khả năng thay thế trước khi sửa.

### Bài 4. Kế thừa chỉ để dùng helper

**PreviewOnlyJob** cần **normalizeId()** của **LegacyJobBase** nhưng không phải job có thể schedule/cancel.

**Gợi ý:** Trích helper thành hàm thuần hoặc value object/collaborator, bỏ quan hệ extends nếu không có is-a đúng nghĩa. Viết test cho quy tắc normalize; không bắt PreviewOnlyJob quảng bá schedule chỉ để dùng một helper.

### Bài 5. Base contract có phép từ chối hợp lệ

Một API quản lý tài liệu có phương thức **write** cho phép trả **FORBIDDEN** nếu actor không có quyền. Một subclass chỉ từ chối ghi với actor không đủ quyền, nhưng ghi đúng với actor hợp lệ.

**Gợi ý:** Việc trả lỗi theo contract không tự vi phạm LSP. Cần kiểm tra khi actor đủ quyền, subclass có đáp ứng hậu điều kiện không. Nếu subclass **không thể ghi với bất kỳ actor nào**, nên xem lại việc nó có thật sự là mutable store.

### Bài 6. Capability thay vì instanceof

~~~ts
async function saveMaybe(
  store: MutableDocumentStore,
  document: DocumentRecord
): Promise<void> {
  if (!(store instanceof AuditArchiveStore)) {
    await store.write(document);
  }
}
~~~

**Gợi ý:** Caller phải biết subtype đặc biệt và có thể silently skip một tác vụ quan trọng. Một use case save nên nhận **DocumentWriter**; một use case preview nhận **DocumentReader**. Kiểm tra danh sách implementation thực và thiết kế cách chọn nguồn phù hợp ở tầng điều phối.

### Bài 7. Phân tách interface có phải lúc nào cũng tốt?

Một team tạo **IRead**, **IWrite**, **IFlush**, **ICommit**, **IRollback**, **IConnect**, **IDisconnect** cho một driver mà mọi consumer luôn cần sử dụng cùng nhau.

**Gợi ý:** Chia theo method có thể làm API rời rạc và tạo trạng thái kết hợp không hợp lệ. Hãy xác định các capability nào **thật sự tồn tại độc lập**, còn operation nào cần một giao thức transaction có chủ sở hữu. ISP không có nghĩa mỗi method một interface.

### Bài 8. Thay superclass làm hỏng DI

Sau khi đổi AuditArchiveStore thành **DocumentReader**, một provider trong DI container vẫn bind nó cho token **DocumentWriter**. Unit test class riêng lẻ vẫn xanh nhưng production autosave gặp lỗi.

**Gợi ý:** Kiểm tra wiring và startup/integration test của DI, không chỉ compile từng module. Provider nào không hỗ trợ write phải bị loại khỏi các đường inject DocumentWriter; kiểm thử behavior thực ở các entry point.

### Bài 9. Một hệ thống có dữ liệu lịch sử

**LegacyArchiveRow** lưu **storeType = "mutable"** dù bản ghi thực không được thay đổi. Nhóm xóa hierarchy cũ và đổi ORM mapping trong cùng PR.

**Gợi ý:** Cần xem serialization/discriminator, migration dữ liệu, cách restore entity và backward compatibility. Đổi thiết kế kiểu không tự sửa dữ liệu lịch sử; thực hiện migration có kiểm tra, không đánh dấu mọi record cũ hợp lệ một cách tùy tiện.

### Bài 10. Hai worker cùng sửa một tài liệu

Sau khi tách interface, cả hai worker đều nhận **DocumentWriter** hợp lệ, cùng nạp version 7 của một tài liệu và cập nhật phiên bản mới. Cuối cùng một thay đổi bị mất.

**Gợi ý:** Đây là lỗi **lost update** tại persistence, không phải Refused Bequest. Cần version/CAS, transaction hoặc chính sách merge tương ứng. Interface đúng giúp rõ khả năng; nó không thay thế concurrency control.

### Bài 11. Khi nào giữ Template Method?

Một abstract **ReportFormatter** kiểm tra đầu vào rồi gọi **formatBody()**; các subclass HTML, CSV và plain text đều tạo ra kết quả đúng hợp đồng định dạng đã công bố.

**Gợi ý:** Không có từ chối hành vi; inheritance có thể rất hợp lý. Kiểm tra các extension point protected có ổn định và subtype không cần override no-op nhiều method. Không xóa kế thừa chỉ vì “composition được ưa chuộng”.

## 24. Checklist review trước khi đổi quan hệ kế thừa

1. **Lớp cha hứa những khả năng nào?** Có hợp đồng công khai về đầu vào, đầu ra và lỗi không?
2. **Lớp con có thật sự làm được mọi khả năng ấy không?** Có throw/no-op/return giả với input hợp lệ không?
3. **Client có phải kiểm tra instanceof, flags hoặc casts** để tránh subclass đặc biệt không?
4. **Hành vi nào lớp con không dùng?** Chỉ là không được gọi trong use case hiện tại hay thực sự không có ý nghĩa?
5. **Quan hệ is-a có đúng không?** Hay chỉ là reuse helper hoặc constructor?
6. **Những invariant nào được chia sẻ thật sự?** Phần chung là hợp đồng hay chi tiết implementation?
7. **Có thể tách read/write/delete hoặc năng lực tương ứng** mà không phá một giao thức nghiệp vụ thống nhất không?
8. **Subclass có phụ thuộc protected state quá sâu** khiến base đổi là vỡ không?
9. **Public API, DI, serializer/ORM và consumer ngoài** có cần lộ trình chuyển đổi không?
10. **Contract test nào chứng minh subtype giữ lời hứa?** Test về lỗi, postcondition và dữ liệu cũ đã đủ chưa?
11. **Cơ chế runtime** như phân quyền, transaction, concurrency và audit có còn cần thiết không?
12. **Thiết kế sau thay đổi** có rõ trách nhiệm hơn, hay chỉ sinh thêm interface/class trung gian?

Một câu trả lời tốt không nhất thiết dẫn đến “xóa extends”. Khi base thật sự là abstraction chung và mọi subtype tuân hợp đồng, **giữ kế thừa** là một lựa chọn hợp lý. Khi subtype chỉ có một phần năng lực và phải chống lại di sản được thừa hưởng, hãy thiết kế lại **hợp đồng và quyền sở hữu hành vi**, không chỉ sửa tên class.

## 25. Tổng kết

**Refused Bequest xảy ra khi một lớp con nhận những hành vi hoặc kỳ vọng của lớp cha mà nó không thể hoặc không nên thực hiện theo hợp đồng đã công bố.** Dấu hiệu mạnh là override method thành **throw/no-op**, caller phải né subtype đặc biệt, hoặc lớp con chỉ muốn dùng một helper nhưng bị kéo theo toàn bộ API không liên quan. Tuy vậy, **một method chưa được sử dụng không tự động là smell**, và một exception được hợp đồng cho phép không mặc nhiên vi phạm LSP.

Trong ví dụ tài liệu, **AuditArchiveStore** có quyền **đọc**, không có quyền **ghi/xóa**. Việc cho nó kế thừa **MutableDocumentStore** khiến type system quảng bá sai khả năng. Tách **DocumentReader**, **DocumentWriter** và **EditableDocumentStore**, để consumer nhận đúng năng lực cần dùng, giúp tránh các nhánh **instanceof** và làm hợp đồng rõ ràng hơn. Khi chỉ cần dùng lại helper, **composition hoặc hàm thuần** có thể phù hợp hơn inheritance.

Mục tiêu của refactoring không phải loại bỏ mọi superclass, mà là **mỗi quan hệ kế thừa phải diễn đạt một lời hứa đúng, mỗi subtype có thể thay thế base theo hợp đồng hợp lý, và mọi khả năng được công bố đều có chủ sở hữu cũng như cách kiểm chứng rõ ràng**. Đánh giá bằng ngữ cảnh, contract test và chi phí thay đổi sẽ đáng tin hơn việc sửa theo công thức “ưu tiên composition” một cách máy móc.
