# Phân biệt quan hệ kiểu con với nhu cầu tái sử dụng một đoạn mã

Một nhóm phát triển tạo lớp **EditableDocumentStore** có hai hành vi: đọc tài liệu và lưu tài liệu. Để dùng lại logic kiểm tra mã tài liệu và đọc từ storage, họ cho **ReadOnlyArchive** kế thừa EditableDocumentStore, rồi ghi đè phương thức **save()** để luôn ném lỗi **ARCHIVE_IS_READ_ONLY**. Mã trông ngắn, nhưng một use case nhận EditableDocumentStore có thể gọi **save()** vì hợp đồng cho phép. Khi được truyền ReadOnlyArchive, cùng use case đột nhiên thất bại trên mọi tài liệu hợp lệ.

Đây là ứng viên điển hình của **Inappropriate Inheritance (kế thừa không phù hợp)**: một lớp được đặt dưới lớp khác **chủ yếu vì muốn tái sử dụng implementation**, trong khi nó **không thực sự đáp ứng hợp đồng hành vi của kiểu cha**. Những biểu hiện thường gặp gồm ghi đè để ném lỗi, method no-op, thay tiền điều kiện, làm yếu hậu điều kiện, hoặc phải cho caller kiểm tra kiểu con trước khi gọi.

Tuy nhiên, **kế thừa không phải luôn sai**. Nếu các kiểu con thực sự có thể thay thế kiểu cha trong các ngữ cảnh đã cam kết, và một phần implementation chung cũng hữu ích, kế thừa có thể là lựa chọn tốt. Ngược lại, **composition** không tự động tốt hơn nếu chỉ chuyển một phụ thuộc khó hiểu từ **extends** sang một đống wrapper.

Bài học thuộc chương **Kế thừa không phù hợp** của module Code Smell, tập trung vào việc **phân biệt quan hệ kiểu con với nhu cầu tái sử dụng một đoạn mã**. Ta sẽ xem một hợp đồng subtype có nghĩa gì, vì sao **“is-a” theo tên gọi** chưa đủ, cách đọc những lời ghi đè đáng nghi, phương án thay thế bằng **role interfaces, composition và hàm thuần**, cũng như quy trình refactoring có test để tránh sửa máy móc.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Diễn đạt sự khác nhau giữa **subtyping theo hợp đồng hành vi** và **kế thừa implementation để tiết kiệm vài dòng**.
2. Dùng **Liskov Substitution Principle (LSP)** như một phép kiểm chứng hành vi: caller dựa vào kiểu cha có tiếp tục hoạt động đúng với kiểu con không?
3. Nhận diện các dấu hiệu như **override ném UnsupportedOperation**, no-op, tiền điều kiện mạnh hơn, hậu điều kiện yếu hơn, lệ thuộc vào **protected state** hoặc kiểm tra **instanceof**.
4. Chọn mô hình phù hợp: **capability/role interfaces**, composition, delegation, module chứa hàm thuần, Value Object, Template Method hoặc giữ kế thừa hợp lệ.
5. Xây dựng **contract tests** cho nhiều implementation mà không bắt loại chỉ đọc đáp ứng hợp đồng ghi.
6. Lập kế hoạch chuyển đổi API/kho dữ liệu, giữ lỗi và side effect khi cần, và đánh giá **chi phí thay đổi** trước–sau.

## 1. Hai mục tiêu rất khác nhau: thay thế và tái sử dụng

Có hai câu hỏi thường bị đánh đồng:

**Câu hỏi A — Quan hệ kiểu con:** “Mọi đối tượng kiểu B có thể được dùng ở chỗ hệ thống chấp nhận A, theo **toàn bộ những cam kết có liên quan** của A không?”

**Câu hỏi B — Tái sử dụng mã:** “B có cần một thuật toán, parser, validation hoặc helper đang được viết trong A không?”

Nếu câu trả lời B là **có**, điều đó **không làm câu trả lời A tự động thành có**. Kế thừa thường mang cả sự chia sẻ implementation **và** quan hệ kiểu con: caller có thể đối xử instance của B như instance của A.

### 1.1. “Là một” theo ngôn ngữ tự nhiên chưa đủ

Ta có thể nói “Kho lưu trữ chỉ đọc là một loại kho tài liệu”. Nhưng một **kho tài liệu có khả năng chỉnh sửa** có cam kết cho phép ghi. Vậy kho chỉ đọc **không phải** kiểu con hành vi của kho có khả năng ghi nếu mọi lần ghi hợp lệ đều bị từ chối.

Trong khi đó, cả hai đều có thể là **nguồn đọc tài liệu**. Quan hệ đúng có thể là:

~~~text
DocumentReader
   ↑        ↑
Archive   EditableStore

DocumentWriter
   ↑
EditableStore
~~~

**Tính chất tập hợp năng lực** quan trọng hơn cách hai class được đặt tên. Đúng hợp đồng mới quyết định có thể thay thế, không phải vì dùng cùng database, cùng entity hoặc cùng thuật toán lấy ID.

### 1.2. Hai câu hỏi chẩn đoán ngắn

- Nếu **xóa inheritance**, mã nào thật sự bị trùng? Đó là một thuật toán cục bộ, một policy, hay cả hợp đồng miền không thể tách?
- Nếu **giữ inheritance**, một caller viết cho kiểu cha có phải biết nó đang nhận đúng kiểu con nào để tránh lỗi không?

Nếu chỉ có vài helper cần dùng lại nhưng caller phải kiểm tra loại cụ thể trước khi gọi, **rủi ro kế thừa sai** mạnh hơn lợi ích tiết kiệm code.

## 2. Thế nào là subtype có thể thay thế?

**Liskov Substitution Principle (LSP)** nhắc rằng: nếu S là một subtype của T, thay một đối tượng T bằng S ở những chỗ hợp đồng T cho phép **không được phá các tính chất đúng mà caller phụ thuộc**.

Trong thực hành code review, kiểm tra ba nhóm cam kết:

| Khía cạnh | Câu hỏi với lớp con |
| --- | --- |
| **Tiền điều kiện (preconditions)** | Có đòi caller làm **nhiều hơn** hợp đồng cha yêu cầu không? |
| **Hậu điều kiện (postconditions)** | Sau lời gọi hợp lệ, lớp con có bảo đảm ít nhất những gì hợp đồng cha hứa không? |
| **Bất biến (invariants)** | Những tính chất kiểu cha phải duy trì có còn đúng qua hành vi lớp con không? |

Ngoài ra phải xét **nghĩa của lỗi, side effect, thứ tự và tính nhất quán** nếu chúng thuộc hợp đồng của caller.

### 2.1. Tiền điều kiện mạnh hơn

Giả sử hợp đồng cha cho phép xử lý mọi **amountVnd nguyên dương**, nhưng lớp con chỉ nhận **amountVnd ≥ 100_000** mà không có cơ chế công khai phù hợp. Caller hợp lệ của kiểu cha có thể dùng 50.000 và bị từ chối bất ngờ.

Một lớp con không nên tự ý **thu hẹp miền đầu vào hợp lệ** đã cam kết của kiểu cha.

### 2.2. Hậu điều kiện yếu hơn

Nếu **save(document)** của kiểu cha cam kết rằng một tài liệu hợp lệ được ghi và có thể đọc lại (ngoại trừ các lỗi đã nêu trong hợp đồng), thì lớp con luôn ném **READ_ONLY** cho mọi đầu vào hợp lệ **không đáp ứng cùng cam kết**.

Nếu một API ghi chỉ hứa “có thể thử lưu, có thể báo không hỗ trợ”, thì lớp chỉ đọc có thể không vi phạm đúng hợp đồng **đó**. Tuy nhiên, một interface quá rộng mà mọi caller đều phải dò xem có hỗ trợ save hay không có thể vẫn là thiết kế kém. **LSP phụ thuộc hợp đồng thực**, không chỉ tên method.

### 2.3. Bất biến bị phá

Nếu lớp cha bảo đảm một tập tài liệu luôn có **ID duy nhất và revision hợp lệ**, lớp con không được bỏ validation rồi lưu tài liệu vi phạm bất biến chỉ để tối ưu hóa. Lớp con có thể thêm khả năng nhưng không được làm suy yếu những bảo đảm mà caller dựa vào.

### 2.4. Lỗi là một phần của hành vi

Không phải cứ phương thức ném exception là vi phạm LSP: I/O có thể timeout, người gọi có thể không có quyền, dữ liệu có thể không hợp lệ. Điều phải phân biệt là:

- **Lỗi được hợp đồng cha dự liệu** và caller biết xử lý.
- **Lỗi mới do thiếu năng lực cốt lõi** mà cha từng bảo đảm.
- **Lỗi có thể xảy ra cho một số trường hợp** với **từ chối mọi input hợp lệ**.

Một implementation của DocumentWriter có thể thất bại do mạng hoặc xung đột version. Điều đó khác với một **ReadOnlyArchive** hoàn toàn không có chức năng ghi nhưng được trình bày như một writer.

## 3. Những tín hiệu của kế thừa không phù hợp

### 3.1. Ghi đè để ném lỗi “không hỗ trợ”

~~~typescript
class ReadOnlyArchive extends EditableDocumentStore {
  override async save(_document: Document): Promise<void> {
    throw new Error("ARCHIVE_IS_READ_ONLY");
  }
}
~~~

Đây là tín hiệu mạnh nếu **save** là hành vi được cam kết của EditableDocumentStore. Lớp con không thực hiện đúng năng lực mà nó công bố qua inheritance.

### 3.2. Ghi đè thành no-op

~~~typescript
class SilentNotifier extends NotificationService {
  override async notify(_message: string): Promise<void> {
    // Không làm gì.
  }
}
~~~

**No-op không tự sai**. Một **Null Object** có thể là implementation hợp lệ nếu hợp đồng cho phép bỏ qua việc gửi, chẳng hạn trong testing hoặc chế độ dry-run đã được định nghĩa. Nhưng nếu hợp đồng cha cam kết **phát thông báo thật**, thay bằng no-op và báo thành công có thể phá hậu điều kiện.

Cần hỏi **caller mong điều gì**, không chỉ phán xét một method trống.

### 3.3. Caller phải hỏi kiểu con

~~~typescript
async function processStore(
  store: EditableDocumentStore,
  doc: Document
): Promise<void> {
  if (store instanceof ReadOnlyArchive) {
    return;
  }

  await store.save(doc);
}
~~~

Nếu nhiều caller phải biết subtype cụ thể để tránh gọi hành vi của base, abstraction đã thất bại: **một đối tượng được tuyên bố là EditableDocumentStore nhưng không thể được đối xử như vậy**.

Không phải mọi **instanceof** là smell; có thể dùng ở mapper, runtime boundary hoặc logic xử lý một loại hợp lệ. Trong ngữ cảnh trên, nó đang bù đắp cho **năng lực được mô hình hóa sai**.

### 3.4. Kế thừa chỉ để dùng một helper protected

~~~typescript
abstract class ReportEngine {
  protected normalizeTitle(value: string): string {
    return value.trim().toUpperCase();
  }

  abstract export(): Promise<void>;
}

class TitlePreview extends ReportEngine {
  // Không có use case xuất report, nhưng vẫn bị buộc triển khai.
  async export(): Promise<void> {
    throw new Error("NOT_SUPPORTED");
  }

  preview(title: string): string {
    return this.normalizeTitle(title);
  }
}
~~~

**TitlePreview** cần một hàm normalize, không nhất thiết là ReportEngine. Một hàm thuần **normalizeTitle()** trong module thích hợp giúp tái sử dụng mà không tuyên bố một subtype không đúng.

### 3.5. Phụ thuộc quá nhiều vào protected state

Nếu các subclass cần đọc/ghi hàng chục field **protected**, một thay đổi biểu diễn nội bộ của base có thể buộc sửa mọi subclass. Kế thừa implementation đang tạo **coupling theo cấu trúc bên trong**.

### 3.6. Hierarchy “is-a” trên giấy nhưng lỗi ở runtime

Các tên như **FastPayment**, **LegacyPayment**, **ReadOnlyRepository**, **CsvOnlyReport**, **SpecialOrder** có thể nghe hợp lý theo cây phân loại. Nhưng nếu một subtype phải vô hiệu hóa phần lớn API của base, cái cây ấy đang phản ánh **tính năng dùng lại**, không phản ánh **hợp đồng có thể thay thế**.

## 4. Ca thực hành: kho tài liệu có chức năng đọc và ghi

Giả định sản phẩm:

- Một **Document** có **id**, **content** và **revision**.
- **id** là chuỗi không trắng, được chuẩn hóa bằng **trim** trong ví dụ.
- **content** là chuỗi; nội dung rỗng được phép.
- **revision** là số nguyên an toàn không âm.
- Một kho tài liệu **có quyền ghi** có thể lưu một Document hợp lệ theo hợp đồng storage được tiêm vào.
- Một kho **archive chỉ đọc** chỉ được phép tra cứu snapshot; nó **không cung cấp chức năng ghi**.
- Lỗi mạng, lỗi lưu trữ hoặc xung đột revision có thể tồn tại theo hợp đồng gateway, nhưng **không được giả vờ rằng một archive chỉ đọc hỗ trợ save**.

Đây là mô hình minh họa, không quy định mọi sản phẩm tài liệu đều cần revision hoặc chấp nhận content rỗng. Hệ thống thực phải xác nhận versioning, permission, cấu trúc dữ liệu và giao dịch trước khi refactor.

### 4.1. Những type đầu vào chung

~~~typescript
type Document = Readonly<{
  id: string;
  content: string;
  revision: number;
}>;

function normalizeDocumentId(value: unknown): string {
  if (typeof value !== "string" || value.trim() === "") {
    throw new Error("INVALID_DOCUMENT_ID");
  }

  return value.trim();
}

function normalizeDocument(document: Document): Document {
  const id = normalizeDocumentId(document.id);

  if (typeof document.content !== "string") {
    throw new Error("INVALID_DOCUMENT_CONTENT");
  }

  if (
    !Number.isSafeInteger(document.revision) ||
    document.revision < 0
  ) {
    throw new RangeError("INVALID_DOCUMENT_REVISION");
  }

  return Object.freeze({
    id,
    content: document.content,
    revision: document.revision
  });
}
~~~

Trong ví dụ, **normalizeDocumentId** và **normalizeDocument** là **các hàm thuần** có thể được dùng lại ở nhiều nơi. Không cần tự động đặt chúng trên một abstract base class chỉ vì hai implementation cùng cần validation.

**Lưu ý TypeScript/runtime:** tham số được khai báo **Document** không tự chứng minh JSON đầu vào là object hợp lệ. Nếu nhận giá trị từ HTTP/DB với kiểu **unknown**, cần parser xác nhận object và các field trước khi gọi **normalizeDocument**. Đừng dùng **as Document** để bỏ qua kiểm tra ranh giới.

## 5. Thiết kế trước refactoring: inheritance vì muốn dùng lại read()

Giả sử tầng lưu trữ có một gateway hỗ trợ đọc và ghi:

~~~typescript
interface MutableDocumentGateway {
  fetch(id: string): Promise<Document | null>;
  put(document: Document): Promise<void>;
}
~~~

Đội phát triển tạo một lớp cụ thể vừa đọc vừa ghi:

~~~typescript
class EditableDocumentStore {
  constructor(
    protected readonly gateway: MutableDocumentGateway
  ) {}

  async read(id: string): Promise<Document | null> {
    return this.gateway.fetch(normalizeDocumentId(id));
  }

  async save(document: Document): Promise<void> {
    await this.gateway.put(normalizeDocument(document));
  }
}
~~~

Lớp này phù hợp nếu mọi instance của nó được kỳ vọng cung cấp cả **read** và **save**.

### 5.1. Lớp con chỉ đọc kế thừa để “đỡ viết lại”

~~~typescript
class ReadOnlyArchive extends EditableDocumentStore {
  override async save(_document: Document): Promise<void> {
    throw new Error("ARCHIVE_IS_READ_ONLY");
  }
}
~~~

Lý do thực tế của inheritance có thể chỉ là: **ReadOnlyArchive muốn dùng lại read()** và cách chuẩn hóa ID. Nhưng khi kế thừa EditableDocumentStore, nó cũng **công bố rằng bản thân là một EditableDocumentStore**.

Hai bất lợi rõ:

1. **Hành vi:** mọi lời gọi **save** hợp lệ đều thất bại vì loại object, không phải vì một lỗi lưu trữ nằm trong hợp đồng.
2. **Phụ thuộc:** constructor của lớp con vẫn đòi **MutableDocumentGateway** có **put()**, dù archive thực tế chỉ có năng lực đọc. Có thể phải truyền một gateway giả hoặc thêm method throw để làm compiler hài lòng.

### 5.2. Caller hợp lệ bị bất ngờ

~~~typescript
async function publishDocumentBefore(
  store: EditableDocumentStore,
  document: Document
): Promise<void> {
  // Hợp đồng tên/kiểu hiện tại gợi ý save được hỗ trợ.
  await store.save(document);
}

const draft: Document = {
  id: "DOC-101",
  content: "Bản thảo",
  revision: 2
};

// Đây là một subtype hợp lệ theo TypeScript.
async function tryWithArchive(
  archive: ReadOnlyArchive
): Promise<void> {
  await publishDocumentBefore(archive, draft);
  // Runtime: ARCHIVE_IS_READ_ONLY.
}
~~~

TypeScript chấp nhận **ReadOnlyArchive** ở vị trí **EditableDocumentStore** vì quan hệ extends. Nhưng **khả năng thay thế theo hợp đồng** thất bại nếu publishDocumentBefore được quyền tin rằng **save** làm việc với tài liệu hợp lệ.

**Điểm quan trọng:** lỗi nằm ở **mô hình năng lực**, không nằm ở câu lệnh **throw** nói chung. Không nên sửa bằng cách để caller bắt **ARCHIVE_IS_READ_ONLY** ở mọi use case và xem đó là bình thường, trừ khi hợp đồng được thiết kế chủ động như một kết quả được dự liệu.

## 6. Thay thế bằng các interface theo năng lực

Thay vì một base class buộc tất cả kiểu con đều vừa đọc vừa ghi, tách hợp đồng **DocumentReader** và **DocumentWriter**.

~~~typescript
interface DocumentReader {
  read(id: string): Promise<Document | null>;
}

interface DocumentWriter {
  save(document: Document): Promise<void>;
}

interface DocumentRepository
  extends DocumentReader, DocumentWriter {}
~~~

Các interface này diễn đạt **năng lực của consumer**:

- Màn hình tra cứu chỉ cần **DocumentReader**.
- Use case lưu bản nháp cần **DocumentWriter**.
- Một workflow thực sự cần cả đọc và ghi mới nhận **DocumentRepository**.
- **ReadOnlyArchive** chỉ cần triển khai **DocumentReader**, nên không có lý do để định nghĩa **save()** rồi ném lỗi.

### 6.1. Lớp lưu trữ có cả hai năng lực

~~~typescript
class DatabaseDocumentRepository implements DocumentRepository {
  constructor(
    private readonly gateway: MutableDocumentGateway
  ) {}

  async read(id: string): Promise<Document | null> {
    const found = await this.gateway.fetch(
      normalizeDocumentId(id)
    );

    return found === null
      ? null
      : normalizeDocument(found);
  }

  async save(document: Document): Promise<void> {
    await this.gateway.put(normalizeDocument(document));
  }
}
~~~

**DatabaseDocumentRepository** tuyên bố rõ cả đọc và ghi và thực thi cả hai. Nó giữ gateway ở trường **private**, không cho caller tự gọi **put** bỏ qua validation.

**Giới hạn:** đây chỉ là ví dụ ở tầng memory/port. Nếu **save** phải kiểm soát xung đột version, transaction hoặc quyền truy cập, gateway/repository thực phải triển khai hợp đồng đó; việc đổi inheritance sang interface **không tự giải quyết lost update**.

### 6.2. Lớp archive chỉ cung cấp năng lực đọc

~~~typescript
interface ArchiveGateway {
  getSnapshot(id: string): Promise<Document | null>;
}

class ArchiveDocumentReader implements DocumentReader {
  constructor(
    private readonly archive: ArchiveGateway
  ) {}

  async read(id: string): Promise<Document | null> {
    const found = await this.archive.getSnapshot(
      normalizeDocumentId(id)
    );

    return found === null
      ? null
      : normalizeDocument(found);
  }
}
~~~

Trong thiết kế mới:

- Archive **không cần** một phương thức **put()** giả.
- Không có override **save()** chỉ để từ chối.
- Cả archive và database dùng chung **normalizeDocumentId** và **normalizeDocument** qua **hàm thuần**.
- Caller chỉ đọc được dùng cả hai; caller cần ghi chỉ được nhận implementation có **save**.
- Các đối tượng có **lý do thay đổi khác nhau**: ArchiveGateway thay theo hệ thống lưu trữ archive; MutableDocumentGateway thay theo kho có ghi.

Ở đây **tái sử dụng mã vẫn diễn ra**, nhưng qua **module chức năng chung** chứ không qua một quan hệ subtype sai.

### 6.3. Dùng đúng kiểu ở caller

~~~typescript
async function showDocument(
  source: DocumentReader,
  id: string
): Promise<string> {
  const doc = await source.read(id);
  return doc === null
    ? "NOT_FOUND"
    : doc.content;
}

async function publishDocument(
  target: DocumentWriter,
  document: Document
): Promise<void> {
  await target.save(document);
}
~~~

**showDocument** có thể dùng **DatabaseDocumentRepository** hoặc **ArchiveDocumentReader**. **publishDocument** chỉ cần một writer, nên không thể vô tình nhận reader-only qua chữ ký kiểu chuẩn.

~~~typescript
function exampleUsage(
  archive: ArchiveDocumentReader,
  database: DatabaseDocumentRepository,
  document: Document
): void {
  void showDocument(archive, document.id);
  void showDocument(database, document.id);

  void publishDocument(database, document);

  // Dòng dưới sẽ bị báo lỗi kiểu nếu bỏ comment:
  // publishDocument(archive, document);
}
~~~

Đó là **lợi ích trước khi chạy chương trình**: API không quảng cáo một năng lực mà implementation không có. Để kiểm thử kiểu cụ thể, có thể dùng **@ts-expect-error** trong file type-test được typecheck bởi CI, thay vì chỉ comment trong code ví dụ.

## 7. Bảo toàn validation và tránh tạo helper sai trách nhiệm

Khi tách inheritance, câu hỏi tự nhiên là: **đặt mã chung ở đâu?**

### 7.1. Hàm thuần khi logic không cần trạng thái

Một phép chuẩn hóa mã tài liệu không phụ thuộc database, network hay trạng thái riêng. Hàm **normalizeDocumentId** thích hợp ở module có chủ sở hữu miền hoặc tầng biên, được import có chủ đích.

Không cần tạo:

~~~typescript
abstract class AbstractDocumentValidatorBase {
  protected normalizeId(id: string): string {
    return id.trim();
  }
}
~~~

chỉ để hai class kế thừa một method duy nhất. Lớp cha sẽ áp đặt mối quan hệ kiểu và vòng đời không cần thiết.

### 7.2. Value Object khi có bất biến riêng đủ quan trọng

Nếu mã tài liệu có định dạng, version, prefix hoặc quy tắc so sánh phức tạp thật, có thể cân nhắc **DocumentId** như một value object có factory/validator. Hai store dùng lại value object đó mà không cần cùng lớp cha.

Không nên tạo value object quá mức chỉ cho một phép **trim** đã rõ và có test; cân nhắc lợi ích so với chi phí xây dựng abstraction.

### 7.3. Composition cho collaborator có hành vi và trạng thái riêng

Nếu cả hai store cần một **DocumentCodec** có phiên bản schema, canonicalization và serialization, họ có thể nhận cùng interface:

~~~typescript
interface DocumentCodec {
  decode(raw: unknown): Document;
  encode(document: Document): unknown;
}
~~~

Một adapter dùng **codec.decode** ở điểm nhận dữ liệu; một repository dùng **codec.encode** trước khi ghi. **Composition** mô tả “dùng một collaborator” chứ không tuyên bố “là một kiểu con của collaborator”.

**Cẩn trọng:** chỉ trích xuất DocumentCodec nếu có nhu cầu thật. Tạo một interface, factory và registry cho một hàm thuần nhỏ có thể là **Premature Generalization**.

### 7.4. Một đoạn mã giống nhau không nhất thiết có cùng ngữ nghĩa

Hai store cùng gọi **trim()** cho ID chưa chắc có chung hợp đồng. Nếu **archive ID** là khóa băm phải giữ nguyên whitespace còn **document ID** là identifier có thể trim, gộp validation sẽ sai. Trước khi DRY, kiểm tra **lý do thay đổi và ngữ nghĩa**, không chỉ cú pháp giống nhau.

## 8. Tái sử dụng bằng composition và delegation khác inheritance như thế nào?

Inheritance:

~~~text
ReadOnlyArchive IS-A EditableDocumentStore
              ↑
    mang theo toàn bộ API và cam kết của cha
~~~

Composition:

~~~text
DatabaseDocumentRepository HAS-A MutableDocumentGateway
ArchiveDocumentReader      HAS-A ArchiveGateway

Cả hai USE normalizeDocumentId / normalizeDocument
~~~

**Composition** giúp một class dùng đối tượng khác để thực hiện một trách nhiệm, không biến class thành subtype của đối tượng đó. Nhưng composition vẫn cần ranh giới rõ.

### 8.1. Delegation hợp lệ

~~~typescript
class CachedDocumentReader implements DocumentReader {
  constructor(
    private readonly source: DocumentReader,
    private readonly cache: Map<string, Document>
  ) {}

  async read(id: string): Promise<Document | null> {
    const key = normalizeDocumentId(id);

    const cached = this.cache.get(key);
    if (cached !== undefined) return cached;

    const found = await this.source.read(key);
    if (found !== null) this.cache.set(key, found);
    return found;
  }
}
~~~

Đây là minh họa **Decorator/Proxy có cache**: nó vẫn là DocumentReader và bổ sung hành vi cache. Tuy nhiên, code chỉ đúng nếu hệ thống có **chính sách freshness/invalidation** thích hợp; với tài liệu hay thay đổi, trả mãi dữ liệu cũ là lỗi. Bài không đề xuất dùng cache trên dữ liệu có cập nhật mà chưa xác nhận chính sách.

### 8.2. Tránh tạo Middle Man mới

~~~typescript
class ReaderManager implements DocumentReader {
  constructor(private readonly reader: DocumentReader) {}

  read(id: string): Promise<Document | null> {
    return this.reader.read(id);
  }
}
~~~

Nếu **ReaderManager** chỉ forward và không bảo vệ public API, boundary hoặc hợp đồng nào, nó có thể là **Middle Man**. Thay sai inheritance bằng một wrapper không có giá trị có thể chỉ chuyển smell sang tên khác.

**Nguyên tắc:** Composition giúp giảm ràng buộc subtype khi nó phản ánh **vai trò hợp lệ và trách nhiệm thực sự**, không phải khi nó chỉ thêm tầng ủy quyền.

## 9. Một sơ đồ quan hệ đúng năng lực

~~~mermaid
flowchart TD
  UI["Viewer / Search Use Case"] --> READ["DocumentReader port"]
  PUB["Publish Draft Use Case"] --> WRITE["DocumentWriter port"]
  DB["DatabaseDocumentRepository"] -. implements .-> READ
  DB -. implements .-> WRITE
  ARCH["ArchiveDocumentReader"] -. implements .-> READ
  DB --> GW["MutableDocumentGateway"]
  ARCH --> AG["ArchiveGateway"]
  DB --> NORMALIZE["Document normalization"]
  ARCH --> NORMALIZE
~~~

Sơ đồ cho thấy **client phụ thuộc vào năng lực thực sự cần**. Nó không đặt **ArchiveDocumentReader** ở dưới **DatabaseDocumentRepository** chỉ vì cả hai đọc tài liệu.

### 9.1. Bảng phụ thuộc trước–sau

| Vấn đề | Trước: inheritance không phù hợp | Sau: capability + composition |
| --- | --- | --- |
| Reader-only có bị buộc cung cấp save? | Có, phải override throw. | Không; chỉ implements DocumentReader. |
| Archive có cần put() giả? | Có thể có vì constructor base. | Không; phụ thuộc ArchiveGateway. |
| Dùng lại normalize ID | Nhờ read() của base. | Qua hàm thuần/module có chủ sở hữu. |
| Caller có thể nhầm reader thành writer? | Có, vì quan hệ extends. | Bị typecheck ngăn trong API chuẩn. |
| Thay cách lưu archive | Có thể chạm base/gateway dùng chung. | Thường được cách ly vào ArchiveGateway/adapter. |
| Thêm thuật toán đọc chung | Có thể chỉnh base và ảnh hưởng subclass. | Có thể chỉnh helper/codec với hợp đồng rõ. |
| Kiểm thử hành vi ghi | Có thể vô tình chạy với archive. | Chỉ chạy contract writer trên implementation có ghi. |

**Đây là những xu hướng thiết kế trong ví dụ**, không phải bảo đảm mọi dự án sẽ có ít file hay ít code hơn. Số abstraction mới, tính tương thích và yêu cầu deploy phải được tính.

## 10. Contract tests: kiểu con phải vượt qua cùng hợp đồng

Một cách quan trọng để phân biệt subtyping hợp lệ và reuse sai là viết **bộ test theo hợp đồng của interface/kiểu cha** rồi chạy với những implementation được công bố là tương thích.

### 10.1. Test hợp đồng đọc cho cả hai loại

Giả sử mỗi implementation được dựng sẵn với một tài liệu **DOC-101**:

~~~typescript
type ReaderFactory = () => Promise<DocumentReader>;

function documentReaderContract(
  label: string,
  create: ReaderFactory
): void {
  describe("DocumentReader: " + label, () => {
    it("loads a known document by ID", async () => {
      const reader = await create();
      const doc = await reader.read("DOC-101");

      expect(doc).toEqual({
        id: "DOC-101",
        content: "Hello",
        revision: 1
      });
    });

    it("returns null for a missing document", async () => {
      const reader = await create();
      expect(await reader.read("MISSING")).toBeNull();
    });

    it("normalizes surrounding ID whitespace", async () => {
      const reader = await create();
      const doc = await reader.read("  DOC-101  ");
      expect(doc?.id).toBe("DOC-101");
    });

    it("rejects a blank ID", async () => {
      const reader = await create();

      await expect(reader.read(" "))
        .rejects.toThrow("INVALID_DOCUMENT_ID");
    });
  });
}
~~~

Bộ test này minh họa **những cam kết đã xác nhận** của DocumentReader: tìm đúng tài liệu, trả null nếu không có, chuẩn hóa ID và từ chối ID trắng.

Nếu hợp đồng thực không cho phép trim, không nên đưa test trim vào contract. **Test phải xuất phát từ đặc tả**, không phát minh quy tắc chỉ vì helper hiện tại làm thế.

### 10.2. Tạo fixture cho hai implementation

~~~typescript
const seed: Document = {
  id: "DOC-101",
  content: "Hello",
  revision: 1
};

documentReaderContract("database", async () => {
  const documents = new Map<string, Document>([
    [seed.id, seed]
  ]);

  const gateway: MutableDocumentGateway = {
    fetch: async id => documents.get(id) ?? null,
    put: async doc => {
      documents.set(doc.id, doc);
    }
  };

  return new DatabaseDocumentRepository(gateway);
});

documentReaderContract("archive", async () => {
  const snapshots = new Map<string, Document>([
    [seed.id, seed]
  ]);

  const archive: ArchiveGateway = {
    getSnapshot: async id => snapshots.get(id) ?? null
  };

  return new ArchiveDocumentReader(archive);
});
~~~

Cả hai implementation **đáp ứng cùng DocumentReader**, nên cùng bộ test là hợp lý. Không cần ép ArchiveDocumentReader chạy test **save** để chứng minh rằng nó không phải writer.

### 10.3. Test riêng cho năng lực ghi

~~~typescript
it("stores an eligible document through DocumentWriter", async () => {
  const writes: Document[] = [];

  const gateway: MutableDocumentGateway = {
    fetch: async () => null,
    put: async document => {
      writes.push(document);
    }
  };

  const store = new DatabaseDocumentRepository(gateway);

  await publishDocument(store, {
    id: " DOC-202 ",
    content: "A new draft",
    revision: 0
  });

  expect(writes).toEqual([{
    id: "DOC-202",
    content: "A new draft",
    revision: 0
  }]);
});
~~~

Test kiểm tra **đầu ra ở boundary ghi** và **validation/normalization**. Nó không đòi biết lớp đang dùng inheritance hay composition.

### 10.4. Một kiểm thử kiểu âm

Trong file type-test có TypeScript strict và cấu hình CI phù hợp, có thể kiểm tra:

~~~typescript
declare const archiveReader: ArchiveDocumentReader;
declare const writableDocument: Document;

// @ts-expect-error: ArchiveDocumentReader không có save().
publishDocument(archiveReader, writableDocument);
~~~

**@ts-expect-error** chỉ dành cho bài kiểm thử kiểu tĩnh: khi compiler báo lỗi như mong đợi, directive được xem là hợp lệ. Không chạy đoạn này như một lệnh gửi dữ liệu thật; nó dùng để chứng minh chữ ký không chấp nhận **reader-only**.

Trong JavaScript thuần, qua **any** hoặc ép kiểu, vẫn có thể bypass typecheck. Runtime input và composition root phải được kiểm soát ở ranh giới phù hợp.

## 11. Test phát hiện sự vi phạm LSP ở thiết kế cũ

Một contract test dành cho **EditableDocumentStore** có thể yêu cầu một lời gọi **save(document hợp lệ)** được ủy quyền tới storage khi không có lỗi đặc biệt.

Với ReadOnlyArchive:

~~~typescript
it("shows why a read-only subtype cannot honor the writer contract", async () => {
  const storage: MutableDocumentGateway = {
    fetch: async () => null,
    put: async () => {
      throw new Error("PUT_SHOULD_NOT_BE_CALLED");
    }
  };

  const archive = new ReadOnlyArchive(storage);

  await expect(archive.save({
    id: "DOC-303",
    content: "Sample",
    revision: 1
  })).rejects.toThrow("ARCHIVE_IS_READ_ONLY");
});
~~~

Test này **không phải một bài test nên giữ để xác nhận subtype tốt**. Nó là phép *minh họa sự bất tương thích*: một consumer được quyền dùng save của base sẽ bị từ chối cố định. Sau khi chuyển sang **ArchiveDocumentReader**, không còn lời gọi **archive.save** trong API đã typecheck.

### 11.1. Contract test khác test riêng của subclass

- **Contract test của Reader** kiểm tra những gì **mọi Reader** hứa.
- **Contract test của Writer** kiểm tra những gì **mọi Writer** hứa.
- **Test riêng của Archive** kiểm tra chính sách snapshot, bất biến archive, lỗi archive và thời gian truy cập.
- **Test riêng của Database** kiểm tra transaction, version/conflict, serialization và lỗi adapter.

Đừng viết một “mega contract” buộc mọi implementation hỗ trợ mọi thao tác nếu domain thực có **nhiều năng lực khác nhau**.

### 11.2. Những phương diện thường bị bỏ sót

Một subtype có thể giữ giá trị trả về nhưng thay đổi **thứ tự sự kiện**, **số lần side effect**, **cách xử lý retry**, **cache freshness** hoặc **khả năng khôi phục lỗi**. Nếu caller dựa vào các nghĩa vụ ấy, contract test cần bảo vệ chúng.

LSP không chỉ là “phương thức có cùng tên và cùng kiểu return”. Tuy nhiên, không nên đặt những yêu cầu về performance, exception hoặc thứ tự không có trong hợp đồng thật chỉ để làm subtype khó đạt hơn.

## 12. Khi nào inheritance vẫn là một lựa chọn hợp lý?

Inheritance có thể đúng khi tồn tại **một abstraction có nghĩa, hợp đồng ổn định và các biến thể đáp ứng được nó**.

### 12.1. Các implementation cùng hợp đồng đọc

~~~typescript
abstract class BaseDocumentReader implements DocumentReader {
  async read(id: string): Promise<Document | null> {
    return this.loadNormalized(
      normalizeDocumentId(id)
    );
  }

  protected abstract loadNormalized(
    normalizedId: string
  ): Promise<Document | null>;
}
~~~

Một reader từ database và một reader từ archive **có thể** kế thừa BaseDocumentReader nếu:

- Cả hai cam kết đúng hợp đồng **DocumentReader**.
- Cách chuẩn hóa ID và luồng read chung thực sự ổn định.
- **loadNormalized** là một điểm mở rộng có ý nghĩa, có test contract.
- Không phải override read để từ chối hoặc thay đổi cách xử lý ID một cách bất ngờ.
- Lợi ích chia sẻ implementation đủ lớn để bù coupling giữa base và subclass.

Nếu code chung chỉ vài dòng, implementation trực tiếp hoặc composition có thể đơn giản hơn. **Kế thừa đúng về subtype** chưa có nghĩa **bắt buộc dùng kế thừa implementation**.

### 12.2. Template Method khi khung thuật toán là hợp đồng chung

Một **Template Method** có thể hữu ích khi nhiều implementation có cùng trình tự:

1. Validate đầu vào.
2. Chuẩn hóa ID.
3. Gọi một hook truy xuất đã được định nghĩa.
4. Xử lý kết quả theo cùng quy tắc.

Các subclass chỉ thay phần hook được thiết kế rõ. Khi dùng kỹ thuật này, cần bảo vệ **hợp đồng hook** và tránh để subclass tự thay đổi bất biến của toàn bộ quy trình.

Không nên dùng Template Method nếu mỗi variant bắt đầu yêu cầu bỏ qua validation, gọi hook khác thứ tự hoặc phải override gần như toàn bộ template. Khi đó abstraction đã không còn thực sự chung.

### 12.3. Subtyping không bắt buộc inheritance concrete class

Trong TypeScript, một class có thể **implements DocumentReader** mà không **extends** bất kỳ base class nào. Đây là ví dụ về **thực hiện hợp đồng trừu tượng** mà không phụ thuộc vào implementation cha.

Trong một số ngôn ngữ, interface, protocol hoặc trait có cơ chế khác nhau. Cần phân biệt **subtyping qua interface/protocol** với **kế thừa trạng thái/implementation** khi so sánh thiết kế.

### 12.4. Không nhầm mọi quan hệ “is-a” với cùng năng lực

“Archive là một dạng storage” có thể đúng về **phân loại đối tượng**, nhưng chưa đủ để kết luận **Archive là một writable storage**. Tên base class cần diễn đạt đúng **bộ năng lực** được cam kết.

## 13. Kế thừa để tái sử dụng mã có những chi phí nào?

| Chi phí | Cơ chế tạo rủi ro |
| --- | --- |
| **Coupling implementation** | Subclass phụ thuộc vào protected method/state và thứ tự thực thi trong base. |
| **Fragile Base Class** | Đổi base có thể làm subclass hỏng dù public API không đổi. |
| **Hợp đồng quá rộng** | Subclass buộc cung cấp method không có ý nghĩa. |
| **Ngoại lệ/no-op “chữa cháy”** | Caller phải kiểm tra subtype hoặc chấp nhận thất bại ngoài dự kiến. |
| **Constructor/dependency thừa** | Subclass phải cấp đối tượng nó không dùng. |
| **Khó cô lập test** | Test subclass cần setup side effect hoặc state của base. |
| **Phân nhánh theo subtype** | Caller quay lại viết if/instanceof, gây Repeated Conditionals. |
| **Lịch sử thay đổi lan rộng** | Sửa công thức dùng chung làm ảnh hưởng cả những biến thể không cùng chính sách. |

Các chi phí trên là tín hiệu, không phải kết luận mọi base class đều xấu. Một hierarchy nhỏ với invariant rõ, contract tests và lịch sử thay đổi ổn định có thể hợp lý.

### 13.1. Protected không phải “private đủ dùng”

Trong inheritance, **protected** cho phép subclass phụ thuộc vào chi tiết state. Điều này đôi khi là API mở rộng có chủ ý, nhưng cũng là một hợp đồng ngầm cần duy trì. Nếu mỗi subclass đòi ghi nhiều protected fields, xem lại **ai thực sự sở hữu bất biến**.

### 13.2. Cùng mã không chắc cùng lý do thay đổi

Hai phương thức **formatAmount** có thể trùng ký tự hôm nay nhưng một cái thuộc hóa đơn thuế, một cái thuộc giao diện giỏ hàng. Gộp chúng vào base class chỉ vì giống cú pháp có thể tạo **kết dính sai** khi chính sách làm tròn của hai miền tách ra.

Đừng biến DRY thành “mọi đoạn mã giống nhau phải nằm ở superclass”.

## 14. Năm câu hỏi khi review một quan hệ extends

1. **Hợp đồng:** base hứa những hành vi, trạng thái và lỗi nào?
2. **Thay thế:** có use case thực chấp nhận base và hoạt động đúng với mọi subclass không?
3. **Override:** subclass có throw/no-op/tăng điều kiện đầu vào hoặc bỏ hậu điều kiện không?
4. **Tái sử dụng:** phần dùng chung là hành vi miền thật hay chỉ một hàm tiện ích?
5. **Độ bền:** nếu thay implementation base, subclass có phải sửa vì chi tiết protected thay đổi không?

Nếu chỉ câu 4 giải thích được inheritance, nên thử **composition hoặc extraction** trước khi quyết định giữ.

## 15. Các phương án thay thế phổ biến

| Tình huống | Phương án đáng thử | Điều cần tránh |
| --- | --- | --- |
| Chỉ dùng lại vài hàm validation/formatting. | Hàm thuần có chủ sở hữu, value object phù hợp. | Một lớp base chỉ để chứa static/protected helpers. |
| Cần chung một collaborator có state. | Composition qua interface rõ. | Wrapper chỉ forward không có nghĩa vụ. |
| Subclass thiếu một năng lực của base. | Tách capability interfaces, đưa method vào đúng interface. | Override để throw/no-op và buộc caller instanceof. |
| Các implementation thực sự cùng hợp đồng. | Interface/protocol; cân nhắc abstract base/Template Method. | Coupling quá sâu vào protected state. |
| Hành vi thay đổi động lúc chạy. | Strategy hoặc chính sách có tên, DI phù hợp. | Phân cấp subclass cho mọi tổ hợp cờ. |
| Các biến thể là tổ hợp độc lập. | Composition của những trục biến thiên. | Tạo lớp cho mọi tích Descartes. |
| Một external SDK cần được chuyển hợp đồng. | Adapter tại ranh giới tích hợp. | Cho domain kế thừa class SDK để gọi vài helper. |
| Một object chỉ có khả năng đọc. | DocumentReader hoặc interface đọc nhỏ. | Quảng cáo DocumentWriter rồi từ chối mọi lần ghi. |

Không phải cứ thay **extends** bằng **implements** là xong: một interface quá rộng hoặc một concrete class đầy method throw vẫn có thể vi phạm hợp đồng.

## 16. Trường hợp nhiều trục biến thiên: tránh “subclass explosion”

Giả sử một hệ thống xuất báo cáo có các trục:

- Định dạng: **CSV**, **JSON**.
- Nguồn dữ liệu: **DB**, **file**.
- Chế độ: **có nén**, **không nén**.

Nếu tạo class cho mọi tổ hợp:

~~~text
CsvDbCompressedExporter
CsvDbPlainExporter
CsvFileCompressedExporter
CsvFilePlainExporter
JsonDbCompressedExporter
...
~~~

Số biến thể có thể là tích số lựa chọn của từng trục, mặc dù format, data source và compression thay đổi độc lập.

Một thiết kế composition có thể biểu diễn:

~~~typescript
interface ReportSource {
  load(): Promise<ReadonlyArray<Record<string, unknown>>>;
}

interface ReportFormatter {
  format(
    rows: ReadonlyArray<Record<string, unknown>>
  ): string;
}

interface Compressor {
  compress(text: string): Promise<Uint8Array>;
}
~~~

Application service có thể phối hợp formatter, source và tùy chọn compressor theo hợp đồng cụ thể. Đây là ví dụ về **tách trục biến thiên độc lập**.

Tuy nhiên, không nên tạo ba interface chỉ vì có ba cờ chưa từng được dùng độc lập. Hãy dựa vào **những biến thể và nhu cầu thay đổi đã được xác nhận**, tránh Premature Generalization.

## 17. Một trường hợp dễ gây nhầm: override có thêm điều kiện miền

Giả sử **BasePaymentMethod.pay(amount)** hứa xử lý mọi amount nguyên dương trong phạm vi hệ thống cho phép. Một subclass **HighValueOnlyPaymentMethod** tự từ chối mọi amount dưới 1 triệu.

Nếu caller dùng base để thanh toán 50.000, subtype này không thể thay thế theo hợp đồng đã nêu. Có thể xử lý bằng:

- **Policy eligibility** được kiểm tra ở use case và loại payment phù hợp.
- Tách một interface có hợp đồng cụ thể hơn cho high-value payment.
- Đưa giới hạn giao dịch vào **hợp đồng chung** nếu mọi implementation vốn được phép từ chối theo cùng loại quy tắc.

Không nên kết luận “mọi giới hạn khác nhau đều vi phạm LSP”. Một **PaymentMethod** có thể có hợp đồng rằng **pay() trả kết quả Declined với lý do** cho giao dịch ngoài giới hạn; khi đó nhiều subtype có thể vẫn phù hợp. Điều quyết định là **hợp đồng mà consumer được quyền tin**, không phải cách viết một exception.

## 18. Null Object, override no-op và dry run: không phán đoán máy móc

Một **NoopLogger** có thể implements interface Logger hợp lệ, vì hợp đồng của logger thường chỉ yêu cầu nhận yêu cầu ghi log, không cam kết mọi thông điệp phải được lưu bền vững. Ngược lại, một **NoopPaymentProcessor** trả “thành công” mà không thực hiện giao dịch tài chính có thể nguy hiểm.

Tương tự, **DryRunPublisher** có thể hợp lệ nếu **interface của nó** biểu diễn kết quả dự kiến và công khai chế độ dry-run. Không thể tự động coi nó là implementation của **Publisher** cam kết phát sự kiện thật.

Phải đánh giá cả **tên hợp đồng, nghĩa của kết quả, tình huống sử dụng và người tiêu thụ**. Một no-op chỉ hợp lệ khi **hành vi rỗng nằm trong hợp đồng**, không phải vì dễ mock.

## 19. Cẩn trọng với TypeScript: extends, implements và structural typing

TypeScript có những đặc điểm cần chú ý khi refactor hierarchy.

### 19.1. extends tạo quan hệ kế thừa class

~~~typescript
class Base {
  greet(): string {
    return "hello";
  }
}

class Derived extends Base {}

const asBase: Base = new Derived();
~~~

Từ khóa **extends** cho phép **reuse implementation** và tạo quan hệ class inheritance. Caller thấy Derived có những thành viên được kế thừa từ Base; compiler không tự xác minh các **cam kết ngữ nghĩa** ngoài kiểu.

### 19.2. implements chỉ kiểm tra hình dạng hợp đồng tĩnh

~~~typescript
interface Greeter {
  greet(): string;
}

class FriendlyGreeter implements Greeter {
  greet(): string {
    return "hello";
  }
}
~~~

**implements** không bắt buộc kế thừa implementation. Một implementation vẫn có thể trả chuỗi sai theo ngữ nghĩa dù typecheck thành công. Contract tests vẫn cần thiết.

### 19.3. Structural typing và ép kiểu

TypeScript thường đánh giá tương thích dựa trên **cấu trúc thành viên**. Một class không khai báo implements vẫn có thể tương thích với interface nếu có các method phù hợp; ngược lại, **any** và assertion có thể vượt qua kiểm tra tĩnh.

Do đó:

- Định nghĩa interface nhỏ theo năng lực để caller không có những method không cần.
- Chạy typecheck trong CI, bật cấu hình kiểm tra nghiêm túc.
- Không dùng **as DocumentWriter** để ép ArchiveDocumentReader thành writer.
- Kiểm tra dữ liệu runtime ở biên; interface không xác thực JSON, DB hoặc plugin ngoài.
- Viết test hợp đồng cho **ngữ nghĩa**, không dựa hoàn toàn vào lỗi biên dịch.

### 19.4. Override là tín hiệu review, không phải chứng minh

Từ khóa **override** giúp làm rõ rằng method lớp con đang ghi đè một thành viên base và có thể giúp compiler phát hiện một số lỗi đặt tên. Nhưng TypeScript không suy luận được rằng override ném lỗi cho mọi đầu vào và như vậy phá LSP.

Khi dùng inheritance, nên review mỗi override theo **tiền điều kiện, hậu điều kiện, bất biến và tác dụng phụ**.

## 20. Quy trình refactoring một hierarchy đáng nghi

### Bước 1 — Viết lại hợp đồng ở mức hành vi

Đừng bắt đầu bằng sơ đồ UML mới. Hỏi caller của **EditableDocumentStore** được quyền mong điều gì từ **read/save**, dữ liệu hợp lệ, lỗi và hiệu lực ghi. Ghi rõ ReadOnlyArchive có thể đáp ứng phần nào.

### Bước 2 — Lập ma trận năng lực

| Loại | Read | Save | Nhu cầu chung thực |
| --- | --- | --- | --- |
| DatabaseDocumentRepository | Có | Có | Normalize ID/document; đọc/ghi qua gateway |
| ArchiveDocumentReader | Có | Không | Normalize ID/document; đọc snapshot |
| SearchIndexReader (nếu có) | Có theo hợp đồng cụ thể | Không | Có thể chỉ dùng lại chuẩn hóa ID |

Không tự gán mọi implementation “storage” đều phải save. Với search index, cần xác nhận **read có trả cùng ngữ nghĩa DocumentReader** không; nếu nó chỉ trả partial document, có thể cần một interface khác.

### Bước 3 — Tìm hành vi ghi đè bất thường

Kiểm tra override throw/no-op, method trả mặc định giả, code phụ thuộc protected, constructor đòi dependency không dùng và các nơi kiểm tra instanceof. Ghi **bằng chứng thực tế**, không chỉ số dòng.

### Bước 4 — Viết characterization và contract tests

Test những lời gọi hợp lệ của base, tình huống lỗi, dữ liệu biên và side effect. Nếu code cũ có bug, phân loại **sửa bug** riêng; không khóa mọi hành vi sai thành hợp đồng vĩnh viễn.

### Bước 5 — Tách năng lực theo use case

Tạo **DocumentReader** và **DocumentWriter** khi chúng thực sự có consumer tương ứng; use case chỉ nhận năng lực cần. Không cần tạo hàng chục interface một-method nếu không có ranh giới hay lý do thay đổi rõ.

### Bước 6 — Tách phần mã chung

Chuyển validation/normalization vào **hàm thuần, value object hoặc collaborator** tùy phạm vi. Tránh để subclass phải kế thừa một gateway có write chỉ vì muốn dùng hàm read.

### Bước 7 — Triển khai các loại theo hợp đồng mới

DatabaseDocumentRepository có read/save; ArchiveDocumentReader chỉ có read. Không để một implementation khai báo DocumentWriter rồi luôn throw UnsupportedOperation cho đầu vào hợp lệ.

### Bước 8 — Di chuyển caller và xử lý tương thích

Thay chỗ chỉ đọc sang DocumentReader, chỗ ghi sang DocumentWriter. Nếu EditableDocumentStore là public API đã phát hành, xem cần adapter/wrapper có thời hạn, deprecation hoặc versioning. Không xóa tên lớp cũ khi consumer ngoài chưa được đánh giá.

### Bước 9 — Kiểm tra persistence và đồng thời

Nếu save dùng revision, xác minh xử lý optimistic locking/transaction của gateway. Refactor kiểu và quan hệ inheritance **không bảo đảm** cập nhật nguyên tử giữa nhiều writer.

### Bước 10 — Đo lợi ích bảo trì

Xác nhận archive không còn gateway giả hoặc override throw; caller ghi không thể nhận archive qua API type-safe; thuật toán chuẩn hóa có một chủ sở hữu đúng; thay cách đọc archive không buộc sửa phần ghi của DB. Nếu composition chỉ làm code khó tìm hơn, hãy đánh giá lại mức abstraction.

## 21. Lưu ý về compatibility khi chuyển khỏi inheritance

### 21.1. API và khả năng gán kiểu là một phần hợp đồng

Nếu thư viện ngoài đang khai báo:

~~~typescript
function processStore(
  store: EditableDocumentStore
): Promise<void> {
  // ...
  return Promise.resolve();
}
~~~

việc loại class cha hoặc đổi thành interface nhỏ có thể khiến code ngoài **không biên dịch được**, ngay cả khi hoạt động nội bộ tốt hơn. Cần có kế hoạch phiên bản và hỗ trợ consumer.

### 21.2. Serialize/deserialize có thể bị ảnh hưởng

Một số hệ thống ghi **tên class**, type discriminator hoặc trạng thái base/subclass vào dữ liệu. Đổi hierarchy có thể làm migration ở storage hoặc message contract cần thiết. Không tự suy rằng mọi thay đổi **extends → implements** là hoàn toàn nội bộ.

### 21.3. Reflection, DI và plugin

Framework có thể dùng constructor, decorator, metadata, registration hoặc reflection để tìm subclass. Khi tách inheritance phải kiểm tra **composition root và plugin contracts**. Một subclass ít phương thức vẫn có thể là extension point có consumer thật.

### 21.4. Không trộn đổi kiến trúc với đổi chính sách nghiệp vụ

Nếu ReadOnlyArchive trước đây được đối xử đặc biệt khi save, quyết định mới là **không expose save**. Đó là cải thiện kiểu/năng lực nhưng có thể thay public signature. Nếu đồng thời đổi thông báo lỗi, quyền truy cập hoặc logic revision, cần ghi rõ các thay đổi riêng và test khác nhau.

## 22. Những cạm bẫy khi “ưu tiên composition”

### 22.1. Wrapper chỉ forward

~~~typescript
class DocumentRepositoryManager {
  constructor(private readonly repository: DocumentRepository) {}

  read(id: string) {
    return this.repository.read(id);
  }

  save(document: Document) {
    return this.repository.save(document);
  }
}
~~~

Nếu manager không bảo vệ contract, policy hoặc boundary riêng, nó có thể chỉ là **Middle Man**. Bỏ inheritance sai không phải lý do để thêm wrapper mới.

### 22.2. Service locator thay cho constructor dependency rõ

~~~typescript
// Ví dụ ý tưởng không khuyến khích:
class ArchiveConsumer {
  read(id: string) {
    // Lấy ngầm dependency từ global service locator.
  }
}
~~~

Nếu một thiết kế bỏ **extends** nhưng dùng service locator toàn cục để lấy đủ thứ service, coupling vẫn tồn tại, chỉ khó nhìn hơn. Composition có ích khi dependency được **khai báo, kiểm soát và có chủ sở hữu rõ**.

### 22.3. Tạo interface cho mọi helper một dòng

Một hàm thuần ổn định đôi khi không cần interface, class, registry, factory hay strategy. Chỉ tạo abstraction khi có contract, nhiều implementation hoặc nhu cầu kiểm thử/lifecycle thực.

### 22.4. Tách capabilities nhưng use case vẫn lấy concrete type

Nếu use case chỉ đọc mà vẫn nhận **DatabaseDocumentRepository**, dù đã có DocumentReader, phụ thuộc chưa được cải thiện. Chỉ đổi tên interface là chưa đủ; **chữ ký của consumer** cần phản ánh năng lực nhỏ nhất thực sự cần.

### 22.5. Gộp mọi behavior thành một “utility class”

Một file **DocumentUtils** chứa serialization, network retry, quyền truy cập, validation và logging có thể trở thành **Large Class** hoặc có nhiều lý do thay đổi. Hãy đặt mã chung theo **trách nhiệm**, không gom vì không còn base class.

## 23. Phân biệt với các code smell gần gũi

| Code smell | Mối quan hệ |
| --- | --- |
| **Refused Bequest** | Subclass không muốn hoặc không thể cung cấp các thành viên/contract được kế thừa. Đây thường là biểu hiện trực tiếp của kế thừa không phù hợp. |
| **Duplicate Code** | Nhu cầu khử lặp có thể thúc đẩy tạo superclass sai. Chỉ gộp logic có cùng nghĩa và lý do thay đổi. |
| **Speculative Generality** | Tạo base class/hook để phục vụ các biến thể chưa có consumer hoặc nhu cầu thật. |
| **Middle Man** | Chuyển từ inheritance sang composition nhưng thêm wrapper chỉ forward. |
| **Feature Envy** | Caller tự đọc protected/public fields để thực hiện quy tắc thuộc lớp khác. |
| **Large Class** | Base class tích lũy đủ behavior để phục vụ mọi subclass, có nhiều lý do thay đổi. |
| **Repeated Conditionals** | Caller liên tục dùng instanceof để tránh method không được hỗ trợ. |
| **Shotgun Surgery** | Đổi base implementation làm nhiều subclass cùng phải sửa. |
| **Primitive Obsession** | Một hierarchy dùng lại string/number không có bất biến rõ; đôi khi value object giải quyết tốt hơn superclass. |
| **Misplaced Behavior** | Hành vi được đưa vào base chỉ để subclass dùng lại dù owner miền khác. |

Đừng cố xử lý mọi smell cùng lúc. Hãy nêu **đường đi từ bằng chứng đến rủi ro**, rồi chọn thay đổi nhỏ nhất với test phù hợp.

## 24. Bài tập tình huống

### Bài A — Kho lưu trữ chỉ đọc kế thừa kho có ghi

Archive kế thừa EditableDocumentStore để dùng read(), còn save() luôn throw.

**Hướng phân tích:** Kiểm tra hợp đồng kiểu cha. Nếu save là năng lực được cam kết, Archive không thay thế được. Tách DocumentReader và DocumentWriter; dùng lại normalize qua hàm thuần hoặc collaborator. Test reader chung, writer riêng.

### Bài B — Hai report dùng chung formatter

CsvReport và HtmlPreview cùng cần **normalizeTitle**. Nhóm tạo **BaseExportJob** có export() và để HtmlPreview override export() throw.

**Hướng phân tích:** Chỉ có nhu cầu dùng lại một helper, không có subtype thật. Trích xuất formatter/value object thay vì cho preview kế thừa export job.

### Bài C — Logger không ghi gì

NoopLogger thực hiện log() nhưng không lưu nội dung. Reviewer kết luận luôn vi phạm LSP.

**Hướng phân tích:** Chưa đủ bằng chứng. Nếu Logger chỉ cam kết nhận lời gọi và hệ thống cho phép sink bỏ qua, no-op hợp lệ. Nếu cam kết audit bền vững, no-op không đủ. Cần hợp đồng cụ thể.

### Bài D — Base Payment cho phép mọi số tiền dương

Một subclass chỉ nhận giao dịch từ 1 triệu trở lên nhưng được truyền tới caller vốn gửi 50.000 hợp lệ.

**Hướng phân tích:** Tiền điều kiện bị mạnh hơn, vi phạm hợp đồng giả định. Có thể tách policy eligibility, dùng kiểu hợp đồng riêng hoặc xác nhận rằng khả năng từ chối là một kết quả đã được base cho phép.

### Bài E — Hai reader cùng hợp đồng

Reader DB và reader archive đều đọc theo ID, trả Document hoặc null, không có save. Cả hai muốn chia sẻ bước normalize ID.

**Hướng phân tích:** Cả hai là subtype hợp lệ của DocumentReader. Có thể implements interface độc lập và dùng hàm chung; một abstract BaseDocumentReader/Template Method cũng có thể đúng nếu trình tự và hook thật sự ổn định. Không có yêu cầu phải dùng extends.

### Bài F — Subclass ghi thẳng vào protected field

BaseAccount kiểm tra số dư không âm qua withdraw(), nhưng VipAccount ghi trực tiếp **protected balance = -100** để cấp tín dụng.

**Hướng phân tích:** Bất biến base bị phá. Nếu VIP cho phép âm theo hạn mức, có thể cần mô hình tín dụng khác hoặc hợp đồng base đủ rộng và được xác thực; không chỉ mở field protected để bypass guard.

### Bài G — Nhiều feature flags tạo cây lớp

Một exporter có hai định dạng, ba nguồn dữ liệu và hai chế độ nén; nhóm tạo 12 subclass tương ứng tổ hợp.

**Hướng phân tích:** Các trục có thể độc lập; cân nhắc composition các strategy theo nhiệm vụ thật. Nhưng không tạo framework động nếu số biến thể nhỏ và cố định mà một cấu hình đơn giản đủ rõ.

### Bài H — Lỗi save do mạng

Một DatabaseDocumentRepository có save(), nhưng đôi khi reject **NETWORK_TIMEOUT**. Reviewer nói nó không thể là DocumentWriter vì có ngoại lệ.

**Hướng phân tích:** Không đúng nếu lỗi I/O nằm trong hợp đồng DocumentWriter. Phân biệt lỗi được dự liệu với implementation không cung cấp năng lực ghi.

### Bài I — Interface đổi mà plugin ngoài đang dùng

Một SDK có abstract class StoragePlugin; hàng chục plugin ngoài kế thừa. Nhóm muốn xóa base ngay vì thấy nhiều subclass không cần một helper.

**Hướng phân tích:** Phải kiểm tra hợp đồng/phiên bản và consumer ngoài. Có thể thiết kế interface mới, adapter chuyển tiếp và kế hoạch deprecation; không phá public API mà chỉ dựa trên repository hiện tại.

### Bài J — Mã trùng nhưng chính sách khác

Hai loại invoice đều có hàm **formatAmount()**, hiện viết giống nhau, nhưng một loại tuân thủ quy tắc thuế còn loại kia hiển thị trên UI.

**Hướng phân tích:** Cần kiểm tra có cùng lý do thay đổi không. Gộp vào superclass vì trùng cú pháp có thể kết dính hai chính sách tương lai độc lập.

### Bài K — Một subclass override mọi method

Class **BatchReadOnlyClient** kế thừa **FullStorageClient**, override gần hết API ghi thành no-op hoặc throw, chỉ giữ lại phương thức fetch.

**Hướng phân tích:** Tín hiệu **Refused Bequest** mạnh. Tách năng lực, cung cấp reader interface và bỏ dependency write trong constructor nếu không cần.

### Bài L — Trường hợp read-only được hợp đồng cha công khai

Interface **StorageSession** mô tả **tryWrite()** trả Result gồm **Unsupported** là kết quả hợp lệ, được tất cả caller xử lý. Một implementation read-only luôn trả Unsupported.

**Hướng phân tích:** Có thể tuân thủ LSP **theo hợp đồng ấy**. Vẫn xem liệu interface có quá rộng và khiến caller phải viết nhánh không cần thiết không. Không dùng heuristic “có Unsupported là subtype sai” khi hợp đồng thực khác.

### Bài M — Composition nhưng có Middle Man

Sau khi bỏ extends, nhóm thêm **ArchiveManager → ArchiveReader → ArchiveGateway**, trong đó hai lớp đầu chỉ gọi qua nhau không có validation, policy hay contract.

**Hướng phân tích:** Có thể xóa wrapper không có giá trị, inject DocumentReader đúng ranh giới. Composition không miễn trừ đánh giá coupling và trách nhiệm.

### Bài N — Kiểu tĩnh cho phép nhưng runtime sai

Một lớp implements DocumentWriter với save() trả Promise.resolve() nhưng không ghi dữ liệu. TypeScript chấp nhận.

**Hướng phân tích:** Cú pháp đúng không bảo đảm hậu điều kiện. Cần contract test với storage fake/integration để bảo vệ điều mà caller mong đợi.

## 25. Checklist khi review kế thừa

Trước khi chấp thuận một quan hệ **extends**, hãy kiểm tra:

- **Hợp đồng:** base thực sự cam kết những năng lực và trạng thái nào?
- **Subtyping:** mọi subclass có thể được dùng ở chỗ nhận base theo các cam kết ấy không?
- **Tiền điều kiện:** subclass có từ chối thêm đầu vào mà base cho phép không?
- **Hậu điều kiện:** subclass có làm yếu kết quả hoặc bỏ side effect được cam kết không?
- **Bất biến:** có đường sửa protected field phá validation của base không?
- **Lỗi:** lỗi do thiếu năng lực có được phân biệt với lỗi hợp lệ trong hợp đồng không?
- **Mục đích extends:** đang chia sẻ một abstraction thật hay chỉ muốn dùng lại vài helper?
- **Coupling:** thay đổi protected implementation của base có gây sửa nhiều subclass không?
- **Consumer:** có instanceof/cast để né subtype không hỗ trợ method không?
- **Phương án:** interface theo năng lực, hàm thuần, value object hoặc composition có đủ không?
- **Template Method:** có một quy trình chung và hook thực sự ổn định nếu vẫn giữ inheritance không?
- **Test:** có contract test cho các implementation, test biên, lỗi và side effect không?
- **Tương thích:** public API, serialization, DI và plugin ngoài có bị ảnh hưởng khi đổi không?
- **Hiệu quả:** thay đổi xong có giảm các đường sai, giảm coupling và làm trách nhiệm rõ hơn không?

Một đề xuất refactoring có thể viết:

> **Dấu hiệu:** ReadOnlyArchive kế thừa EditableDocumentStore chỉ để dùng lại read()/normalizeId(), nhưng override save() để luôn ném ARCHIVE_IS_READ_ONLY.  
> **Hợp đồng bị ảnh hưởng:** Caller nhận EditableDocumentStore có quyền thực hiện save trên tài liệu hợp lệ. ReadOnlyArchive không cung cấp năng lực ấy.  
> **Phương án:** Tách DocumentReader và DocumentWriter. DatabaseDocumentRepository thực hiện cả hai; ArchiveDocumentReader chỉ thực hiện DocumentReader. Đưa normalizeDocumentId/normalizeDocument về module có chủ sở hữu.  
> **Kiểm chứng:** Chạy DocumentReader contract với cả database/archive; DocumentWriter contract riêng cho database; kiểm tra input sai, ID có whitespace, kết quả đọc, dữ liệu ghi và lỗi.  
> **Phụ thuộc:** Archive không cần MutableDocumentGateway.put giả, không override save để throw.  
> **Tương thích:** Xem consumer của lớp cũ, public SDK/DI/serialization và giữ adapter nếu cần.  
> **Tiêu chí:** Caller chỉ đọc có thể dùng cả hai; caller ghi không thể được đưa archive như writer trong code typecheck; không thêm wrapper trung gian vô ích.

## Kết luận

**Kế thừa không phù hợp** xuất hiện khi một quan hệ **extends** được chọn chỉ vì tiện **tái sử dụng implementation**, trong khi lớp con không thể giữ những cam kết hành vi của lớp cha. Các dấu hiệu như override ném lỗi, no-op, kiểm tra **instanceof** hoặc dependency write giả trong một reader-only thường cho thấy **mô hình năng lực không đúng**, chứ không đơn thuần là thiếu một helper.

Hãy phân biệt rõ: **subtyping** nói về khả năng **thay thế theo hợp đồng**, còn **code reuse** có thể giải quyết bằng hàm thuần, value object, composition, delegate hoặc một abstract base đúng nghĩa. Inheritance vẫn có chỗ đứng khi các subclass cùng chia sẻ một hợp đồng ổn định, đáp ứng LSP và một template chung đem lại lợi ích thật.

**Mục tiêu refactoring không phải xóa mọi quan hệ kế thừa, mà là để mỗi kiểu công bố đúng năng lực, mọi caller dựa được vào hợp đồng của nó và mã dùng chung không tạo ra những phụ thuộc, ngoại lệ hay trạng thái sai không cần thiết.**
