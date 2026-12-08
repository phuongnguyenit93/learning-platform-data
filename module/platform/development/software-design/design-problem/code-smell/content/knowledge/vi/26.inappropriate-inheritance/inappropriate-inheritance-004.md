# Đánh giá khả năng thay thế lớp cha bằng lớp con theo kỳ vọng bên gọi

Một service nhận `DocumentStore` và tin rằng nó có thể **lưu tài liệu rồi đọc lại ngay**. Developer muốn thêm kho lưu trữ chỉ đọc, bèn tạo `ReadOnlyDocumentStore extends DocumentStore` và override `save()` để ném lỗi `"Read-only"`. TypeScript chấp nhận quan hệ kế thừa, nhưng consumer vẫn gọi `save()` đúng theo hợp đồng lớp cha và thất bại. Nếu consumer phải viết `if (store instanceof ReadOnlyDocumentStore)` để tránh gọi một phương thức được hứa hẹn là có thể dùng, lớp con **không thực sự thay thế được lớp cha**.

Đó là một biểu hiện điển hình của **Inappropriate Inheritance** (*kế thừa không phù hợp*). Mã có thể dùng đúng cú pháp `extends`, đúng tên phương thức, đúng kiểu trả về nhưng vẫn phá những kỳ vọng về **đầu vào hợp lệ, kết quả, bất biến, tác dụng phụ, lỗi và thời điểm** mà bên gọi dựa vào.

Bài học thuộc chương **Kế thừa không phù hợp** trong module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện các code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn kỹ thuật refactoring phù hợp thay vì sửa máy móc. Trọng tâm ở đây là:

> **Lớp con chỉ có thể thay thế lớp cha trong một ngữ cảnh cụ thể nếu mọi hành vi mà consumer được phép kỳ vọng ở lớp cha vẫn được bảo đảm khi thay bằng lớp con.** Tương thích chữ ký phương thức là điều kiện cần ở nhiều hệ thống kiểu tĩnh, nhưng **không đủ** để bảo đảm tương thích hành vi.

Ta sẽ sử dụng nguyên lý **Liskov Substitution Principle (LSP)**, ví dụ TypeScript trước–sau, phép kiểm thử hợp đồng bên gọi, sơ đồ lựa chọn thiết kế và các tình huống khi nên giữ kế thừa hoặc đổi sang interface, composition hay delegation.

## 1. "Thay thế được" nghĩa là gì?

Hãy xét một hàm nhận kiểu `Base`:

~~~ts
function executeWithBase(value: Base): Result {
  // Sử dụng các hành vi đã được hợp đồng Base cam kết.
  return value.perform();
}
~~~

`Base` và `Result` ở đây là các tên kiểu minh họa. Nếu `Derived extends Base`, ta có thể truyền `Derived` vào `executeWithBase` khi ngôn ngữ cho phép. Nhưng **thay thế hợp lệ về mặt hành vi** đòi hỏi:

- Consumer không phải biết đối tượng thực tế là `Base` hay `Derived` để được phục vụ đúng hợp đồng.
- Đầu vào hợp lệ theo `Base` không bị `Derived` từ chối bằng điều kiện mới tùy tiện.
- Kết quả, bất biến và các tác dụng phụ mà `Base` cam kết không bị suy yếu.
- Các lỗi, trạng thái và bảo đảm thời gian có ý nghĩa với consumer vẫn được giữ.
- Consumer không phải thêm nhánh đặc biệt như `instanceof Derived` để sửa hành vi mà sự kế thừa gây ra.

Một lớp con **có thể thay đổi cách cài đặt** mà vẫn thay thế được: dùng cache có invalidation đúng, lưu dữ liệu trong database thay vì RAM, hoặc tối ưu thuật toán mà giữ hợp đồng. LSP không đòi hỏi hai implementation giống từng dòng code hay mọi chi tiết nội bộ.

### 1.1. Kỳ vọng của consumer là điểm xuất phát

Ví dụ consumer nói:

> "Khi tôi lưu một tài liệu hợp lệ và `save()` trả về thành công, lời gọi `findById()` tiếp theo phải trả lại nội dung vừa lưu."

Đây là kỳ vọng có thể viết test. Nó quan trọng hơn việc lớp con có override `save` hay lớp cha có `protected Map`. Một lớp con trả dữ liệu cũ, ném `UnsupportedOperation` hoặc xác nhận thành công trước khi dữ liệu sẵn sàng đều có thể phá kỳ vọng này.

### 1.2. Không phải mọi đặc điểm của lớp cha đều là hợp đồng

Consumer có quyền dựa vào **những bảo đảm được công bố**: kiểu dữ liệu, ngữ nghĩa phương thức, các lỗi dự kiến, bất biến trạng thái và nhất quán theo thời điểm. Nó không mặc nhiên có quyền đòi lớp con dùng cùng cấu trúc mảng, cùng thuật toán hay cùng số lần cấp phát như lớp cha.

Vì vậy phải làm rõ hợp đồng trước khi phán xét. Nếu lớp cha chỉ hứa *ghi bất đồng bộ theo mô hình eventual consistency*, consumer không thể tự giả định đọc lại ngay sẽ thấy giá trị mới. Nếu lớp cha hứa **read-your-writes**, lớp con không thể tự đổi sang eventual consistency mà không đổi giao diện/hợp đồng.

## 2. Nguyên lý Liskov Substitution: tương thích hành vi, không chỉ cú pháp

LSP thường được diễn đạt: **nếu S là kiểu con của T, một chương trình sử dụng T phải tiếp tục đúng khi thay các đối tượng T bằng S**, theo các thuộc tính được đặc tả cho T.

Để áp dụng trong review, hãy chia hợp đồng thành các nhóm:

| Thành phần hợp đồng | Lớp cha cam kết | Lớp con cần giữ |
| --- | --- | --- |
| **Tiền điều kiện (*preconditions*)** | Điều kiện để caller được phép gọi | Không được **siết chặt** và từ chối thêm đầu vào mà cha chấp nhận |
| **Hậu điều kiện (*postconditions*)** | Kết quả/trạng thái bảo đảm sau khi thành công | Không được **làm yếu** bảo đảm mà caller dựa vào |
| **Bất biến (*invariants*)** | Trạng thái luôn phải hợp lệ | Không được phá bất biến chung của đối tượng |
| **Ngoại lệ và failure semantics** | Khi nào có thể lỗi, lỗi có nghĩa gì | Không được biến lời gọi hợp lệ thành lỗi mới ngoài hợp đồng |
| **Tác dụng phụ** | Lưu, cập nhật, phát event, không mutate input... | Không thêm/bỏ tác dụng phụ quan trọng một cách bất ngờ |
| **Thời điểm và tính nhất quán** | Khi Promise resolve, dữ liệu có sẵn đến mức nào? | Giữ bảo đảm về quan sát kết quả, thứ tự và vòng đời |
| **Quyền sử dụng** | Caller có thể gọi năng lực nào? | Không âm thầm loại bỏ năng lực đã cam kết |

### 2.1. Tiền điều kiện: lớp con không nên yêu cầu **nhiều hơn**

Giả sử `DocumentStore.save` cho phép mọi tài liệu có ID không rỗng và nội dung chuỗi. Một lớp con mới chỉ chấp nhận nội dung dưới 100 ký tự. Nếu caller được phép lưu 500 ký tự theo hợp đồng cha, lớp con đã siết tiền điều kiện và có thể phá caller.

Lớp con có thể **nới lỏng** tiền điều kiện: hỗ trợ thêm một định dạng hợp lệ, miễn không làm thay đổi những lời gọi đã hợp lệ. Nhưng phần hỗ trợ mở rộng không được tạo ra các trường hợp bất thường ảnh hưởng bảo đảm cũ.

### 2.2. Hậu điều kiện: lớp con không nên bảo đảm **ít hơn**

Nếu `save(document)` trả thành công nghĩa là tài liệu đã có thể đọc lại, lớp con trả thành công rồi ghi vào queue mà chưa thể đọc lại thì đã làm yếu hậu điều kiện. Nó có thể là một cách lưu bất đồng bộ hợp lệ, nhưng cần **hợp đồng khác** hoặc xác nhận lại phạm vi nhất quán.

### 2.3. Bất biến và lịch sử trạng thái

Nếu một entity không thể chuyển từ `cancelled` về `confirmed` theo hợp đồng cha, lớp con không nên cho phép chuyển trạng thái đó chỉ vì có một setter riêng. Tương tự, nếu một `DocumentStore` bảo đảm nội dung lưu theo ID nhất quán, lớp con không được âm thầm làm rơi dữ liệu hoặc trả dữ liệu từ ID khác.

Một số vi phạm chỉ lộ ra qua **chuỗi lời gọi**: `save(A)` → `save(A')` → `findById(A)`. Vì vậy test một phương thức riêng lẻ thường chưa đủ để đánh giá substitutability.

### 2.4. LSP không yêu cầu "lớp con phải giống lớp cha ở mọi quan sát"

Lớp con có thể trả thêm metadata, chạy nhanh hơn, ghi log phục vụ vận hành hoặc hỗ trợ thêm chức năng nếu các việc đó **không làm vỡ cam kết cho consumer**. Nhưng nếu hợp đồng cấm tác dụng phụ, yêu cầu deterministic output, giới hạn timeout hoặc đòi idempotency, những khác biệt này có thể quan trọng.

Đừng biến LSP thành luật "không bao giờ override"; hãy biến nó thành **câu hỏi kiểm chứng được về hợp đồng và người sử dụng**.

## 3. Vì sao TypeScript chấp nhận kế thừa nhưng chương trình vẫn sai?

TypeScript kiểm tra **hình dạng kiểu và chữ ký** ở compile time, nhưng không thể tự chứng minh phần lớn quy tắc nghiệp vụ:

~~~ts
class BaseNotifier {
  async send(message: string): Promise<void> {
    if (!message.trim()) {
      throw new Error("Message required");
    }
  }
}

class RestrictedNotifier extends BaseNotifier {
  override async send(message: string): Promise<void> {
    if (message.length > 20) {
      throw new Error("Too long for this notifier");
    }
    await super.send(message);
  }
}
~~~

Compiler thấy `send(message: string): Promise<void>` phù hợp. Nhưng nếu hợp đồng `BaseNotifier` cho phép bất kỳ chuỗi không rỗng nào, `RestrictedNotifier` **từ chối thêm** chuỗi dài trên 20 ký tự. Nếu một caller hợp lệ gửi thông báo dài 50 ký tự, thay bằng `RestrictedNotifier` sẽ khiến chương trình thất bại.

Đây là minh họa thuần về **tiền điều kiện bị siết chặt**. `BaseNotifier` ở đây không thực hiện I/O thật; một implementation production cần mô tả ngữ nghĩa `send`, tính bền vững và lỗi rõ hơn. Mục tiêu của snippet là chứng minh rằng **khớp type không đủ bảo đảm hành vi**.

### 3.1. `override` không kiểm chứng LSP

Từ khóa `override` giúp compiler kiểm tra có phương thức cha để ghi đè; cấu hình `noImplicitOverride` còn có thể yêu cầu sử dụng `override`. Đây là công cụ tốt chống đổi tên nhầm, **không phải bằng chứng về behavioral subtyping**.

Ngoài ra, TypeScript là hệ thống kiểu có nhiều đặc điểm *structural*. Cùng một interface có thể được nhiều class triển khai mà **không có quan hệ `extends`**, và các class vẫn có thể vi phạm cùng một hợp đồng hành vi. Do đó, LSP là vấn đề **thiết kế hợp đồng** rộng hơn kế thừa class.

## 4. Ví dụ trước: kho tài liệu chỉ đọc kế thừa kho có quyền ghi

Giả sử một module lưu tài liệu đang dùng hợp đồng:

- `save(document)` chấp nhận ID không rỗng và nội dung chuỗi (kể cả chuỗi rỗng).
- Sau khi `await save(document)` thành công, `findById(document.id)` trả **nội dung vừa lưu**.
- Lưu cùng ID lần hai **thay thế** nội dung trước.
- Với ID hợp lệ chưa tồn tại, `findById` trả `undefined`.
- Không có thao tác nào tự tạo tài liệu khi chỉ đọc.
- Ví dụ minh họa dùng bộ nhớ trong một process; chưa bàn về database, phân quyền, độ bền qua restart hay concurrent transactions.

### 4.1. Lớp cha có cả đọc và ghi

~~~ts
// document-before.ts
export type Document = Readonly<{
  id: string;
  content: string;
}>;

export class DocumentStore {
  private readonly records = new Map<string, string>();

  async save(document: Document): Promise<void> {
    if (
      !document ||
      typeof document.id !== "string" ||
      !document.id.trim() ||
      typeof document.content !== "string"
    ) {
      throw new Error("Invalid document");
    }
    this.records.set(document.id, document.content);
  }

  async findById(id: string): Promise<Document | undefined> {
    if (typeof id !== "string" || !id.trim()) {
      throw new Error("Invalid document id");
    }
    const content = this.records.get(id);
    return content === undefined
      ? undefined
      : { id, content };
  }
}
~~~

`DocumentStore` sở hữu cả hai năng lực: **đọc** và **ghi**. Theo hợp đồng ví dụ, một caller nhận `DocumentStore` có thể sử dụng cả `save` lẫn `findById`.

### 4.2. Lớp con chỉ đọc: chữ ký hợp lệ, hành vi không thay thế được

~~~ts
// Cùng file document-before.ts
export class ReadOnlyDocumentStore extends DocumentStore {
  override async save(document: Document): Promise<void> {
    void document;
    throw new Error("Read-only store cannot save");
  }
}
~~~

Lớp con **được phép kế thừa về cú pháp**, nhưng giờ **mọi lời gọi `save` hợp lệ đều thất bại**. Tên "ReadOnly" giúp người đọc nhận ra ý định, song **caller qua kiểu cha không được yêu cầu biết và tránh lớp con này**.

Đây là vi phạm **tiền điều kiện và khả năng thực thi**: để `save` không lỗi, caller bị buộc phải có "đối tượng không phải ReadOnlyDocumentStore" — một điều kiện bổ sung mà hợp đồng cha không đặt ra.

### 4.3. Consumer thực tế phơi bày lỗi

~~~ts
// document-consumer-before.ts
import {
  type Document,
  DocumentStore,
} from "./document-before";

export async function saveThenRead(
  store: DocumentStore,
  document: Document
): Promise<Document> {
  await store.save(document);
  const reloaded = await store.findById(document.id);
  if (!reloaded) {
    throw new Error("Saved document disappeared");
  }
  return reloaded;
}
~~~

`saveThenRead` không biết lớp con nào được truyền vào. Nó chỉ thực hiện hai lời gọi mà **hợp đồng `DocumentStore` cho phép**. Với `new DocumentStore()`, hàm hoạt động. Với `new ReadOnlyDocumentStore()`, lời gọi `save` ném lỗi cho tài liệu hợp lệ.

### 4.4. Anti-pattern: caller phải kiểm tra loại con

~~~ts
async function processStore(
  store: DocumentStore,
  document: Document
): Promise<void> {
  if (store instanceof ReadOnlyDocumentStore) {
    // Bỏ qua bước ghi để tránh lỗi.
    return;
  }
  await store.save(document);
}
~~~

Ở đây `DocumentStore`, `Document` và `ReadOnlyDocumentStore` là các kiểu của `document-before.ts`. Nhánh `instanceof` không sửa quan hệ kế thừa, mà **chuyển gánh nặng sửa sai sang caller**.

Nếu thêm `ArchivedStore`, `RemoteStore` hoặc `DraftStore` với những giới hạn mới, mỗi caller lại phải biết thêm lớp con. Đây là cơ chế sinh ra **Repeated Conditionals, Shotgun Surgery và coupling vào implementation**.

**Lưu ý:** không phải mọi `instanceof` đều sai; có những giao thức dùng type guard hợp lệ. Dấu hiệu đáng lo là consumer phải nhận diện **để né phương thức mà kiểu cha đã hứa là dùng được**.

## 5. Cần kiểm chứng chính xác điều gì ở lời gọi trước–sau?

Mỗi phương thức nên được mô tả bằng một **hợp đồng quan sát được**, không chỉ bằng chữ ký.

| Phép sử dụng | Đầu vào hợp lệ | Kỳ vọng theo lớp cha | Lỗi lớp con có thể gây |
| --- | --- | --- | --- |
| `save({id:"a", content:"hello"})` | ID không rỗng, nội dung chuỗi | Thành công | ReadOnly ném `UnsupportedOperation` |
| `save({id:"a", content:""})` | Nội dung rỗng **được cho phép** | Lưu chuỗi rỗng | Lớp con từ chối nội dung rỗng |
| `save` rồi `findById` | Hai thao tác tuần tự | Đọc đúng nội dung vừa lưu | Cache stale hoặc ghi eventual |
| `save` cùng ID lần hai | Cùng ID, nội dung mới | Ghi đè bản cũ | Lớp con chỉ thêm mới, không hỗ trợ overwrite |
| `findById("missing")` | ID hợp lệ chưa tồn tại | `undefined` | Lớp con ném lỗi không tìm thấy |
| `findById("a")` nhiều lần | Không có thao tác ghi xen giữa | Nội dung không tự đổi | Lớp con dùng nguồn dữ liệu ngầm không ổn định |
| Lỗi validation | ID/kiểu dữ liệu sai | Lỗi hợp đồng đã định nghĩa | Lớp con âm thầm sửa hoặc nuốt lỗi |

Một **contract test** cần chạy **qua giao diện mà consumer biết**, gồm cả chuỗi lời gọi. Nếu chỉ test `save` trả một `Promise<void>`, ta không biết `findById` có tuân read-your-writes hay không.

### 5.1. Đọc được không đồng nghĩa ghi được

Kho archive chỉ đọc có thể hoàn toàn phù hợp với consumer chỉ cần **tra cứu tài liệu**. Điều sai là bắt archive tự nhận nó có **đầy đủ khả năng của writable store** thông qua kế thừa.

Nói cách khác:

> **Không phải `ReadOnlyDocumentStore` là thiết kế sai; quan hệ `ReadOnlyDocumentStore extends DocumentStore` mới đáng nghi nếu `DocumentStore` đã cam kết khả năng ghi.**

Đây là cơ sở để tách hợp đồng theo **năng lực mà caller thực sự cần**.

## 6. Sau refactoring: tách interface đọc và ghi theo năng lực

Một lựa chọn phù hợp là **Interface Segregation** và **Replace Inheritance with Delegation/Implementation** khi cần. Ta định nghĩa các hợp đồng nhỏ:

- `DocumentReader`: được đọc tài liệu theo ID.
- `DocumentWriter extends DocumentReader`: ngoài đọc còn cam kết lưu và đọc lại nội dung đã lưu.

Một kho archive chỉ cần triển khai `DocumentReader`. Một kho có thể ghi triển khai `DocumentWriter`. Không yêu cầu class chỉ đọc phải kế thừa một class có `save`.

### 6.1. TypeScript: hợp đồng phía consumer

~~~ts
// document-contract.ts
export type Document = Readonly<{
  id: string;
  content: string;
}>;

export interface DocumentReader {
  /**
   * Với id không rỗng, trả tài liệu hoặc undefined nếu thiếu.
   * Không có side effect ghi.
   */
  findById(id: string): Promise<Document | undefined>;
}

export interface DocumentWriter extends DocumentReader {
  /**
   * Với id không rỗng và content là chuỗi:
   * lưu/ghi đè tài liệu; khi Promise hoàn tất thành công,
   * findById(id) phải trả nội dung vừa ghi.
   */
  save(document: Document): Promise<void>;
}
~~~

TypeScript không tự enforce lời hứa trong comment; **test và implementation** phải bảo vệ semantics. Việc đặt `DocumentWriter extends DocumentReader` ở đây là hợp lý nếu trong miền này **mọi writable store cũng có thể đọc**. Nếu hệ thống có **write-only command port**, nó có thể là interface độc lập, không phải buộc kế thừa `DocumentReader`.

### 6.2. Kho RAM có cả đọc và ghi

~~~ts
// in-memory-document-store.ts
import {
  type Document,
  type DocumentWriter,
} from "./document-contract";

function assertValidId(id: string): void {
  if (typeof id !== "string" || !id.trim()) {
    throw new Error("Invalid document id");
  }
}

export class InMemoryDocumentStore implements DocumentWriter {
  private readonly records = new Map<string, string>();

  async save(document: Document): Promise<void> {
    if (
      !document ||
      typeof document.content !== "string"
    ) {
      throw new Error("Invalid document");
    }
    assertValidId(document.id);
    this.records.set(document.id, document.content);
  }

  async findById(id: string): Promise<Document | undefined> {
    assertValidId(id);
    const content = this.records.get(id);
    return content === undefined
      ? undefined
      : { id, content };
  }
}
~~~

Class này có thể được truyền vào bất kỳ consumer nào nhận `DocumentReader` **hoặc** `DocumentWriter`. Với các trường trong ví dụ đều là primitive, trả object mới bảo đảm consumer không có alias mutable vào `Map` nội bộ.

### 6.3. Archive chỉ đọc không phải giả vờ có `save`

~~~ts
// archive-document-reader.ts
import {
  type Document,
  type DocumentReader,
} from "./document-contract";

export class ArchiveDocumentReader implements DocumentReader {
  private readonly records: ReadonlyMap<string, string>;

  constructor(seed: readonly Document[]) {
    this.records = new Map(
      seed.map((document) => [
        document.id,
        document.content,
      ] as const)
    );
  }

  async findById(id: string): Promise<Document | undefined> {
    if (typeof id !== "string" || !id.trim()) {
      throw new Error("Invalid document id");
    }
    const content = this.records.get(id);
    return content === undefined
      ? undefined
      : { id, content };
  }
}
~~~

`ArchiveDocumentReader` không có `save`; đây là **thiếu năng lực có chủ đích**, không phải ngoại lệ bất ngờ ở runtime. Vì nó đáp ứng `DocumentReader`, mọi consumer chỉ cần đọc có thể dùng nó.

Trong ví dụ, constructor nhận seed được xem là **dữ liệu đã validate và không trùng ID**. Nếu dùng dữ liệu ngoài, cần validate ID, nội dung và chính sách khi có duplicate trước khi tạo Map. Với seed cùng ID nhiều lần, `Map` giữ giá trị của lần xuất hiện sau; đó là lựa chọn có thể không phù hợp với hợp đồng archive thực.

`ReadonlyMap` chỉ ngăn thao tác sửa qua tham chiếu được khai báo kiểu readonly; việc không export bản Map và không cung cấp phương thức ghi mới là **ranh giới ownership quan trọng**. Nó không là bằng chứng rằng dữ liệu storage bên ngoài không bao giờ thay đổi.

### 6.4. Hai consumer với hai loại kỳ vọng

~~~ts
// document-consumers.ts
import {
  type Document,
  type DocumentReader,
  type DocumentWriter,
} from "./document-contract";

export async function readContent(
  reader: DocumentReader,
  id: string
): Promise<string | undefined> {
  return (await reader.findById(id))?.content;
}

export async function saveThenRead(
  writer: DocumentWriter,
  document: Document
): Promise<Document> {
  await writer.save(document);
  const saved = await writer.findById(document.id);
  if (!saved) {
    throw new Error("Saved document disappeared");
  }
  return saved;
}
~~~

Hàm `readContent` **không cần biết** nó đang đọc từ RAM, archive hay database. Hàm `saveThenRead` tuyên bố rõ rằng nó **cần quyền ghi**; compiler không cho truyền một `ArchiveDocumentReader` được khai báo kiểu thích hợp vào vị trí `DocumentWriter`.

Thay vì đưa trách nhiệm né lỗi sang runtime, thiết kế đã diễn đạt **khác biệt năng lực bằng hợp đồng**. Đây cũng là cách giảm nhánh `instanceof` và giảm Shotgun Surgery khi thêm kiểu kho mới.

### 6.5. Quan hệ sau thay đổi

~~~mermaid
flowchart TD
    A["Consumer chỉ đọc"] --> R["DocumentReader"]
    B["Consumer cần lưu + đọc lại"] --> W["DocumentWriter"]
    W -- "extends theo hợp đồng" --> R
    C["ArchiveDocumentReader"] -. "implements" .-> R
    D["InMemoryDocumentStore"] -. "implements" .-> W
    B --> E["save rồi findById"]
~~~

**Kế thừa interface** ở sơ đồ là quan hệ hợp đồng: đối tượng `DocumentWriter` thật sự đáp ứng năng lực `DocumentReader`. Ta đã bỏ quan hệ kế thừa class sai ngữ nghĩa mà **không phải bỏ mọi hình thức kế thừa**.

## 7. Kiểm thử đúng trọng tâm: test từ góc nhìn bên gọi

Đánh giá khả năng thay thế cần kiểm tra **hành vi mà consumer thực sự quan sát**, thay vì chỉ test phương thức mới được override.

### 7.1. Tái hiện vi phạm trong thiết kế cũ

Ví dụ Vitest chạy trên các đoạn code minh họa ở mục 4:

~~~ts
// document-before.test.ts
import { describe, expect, it } from "vitest";
import {
  DocumentStore,
  ReadOnlyDocumentStore,
} from "./document-before";
import { saveThenRead } from "./document-consumer-before";

const sample = { id: "doc-1", content: "hello" };

describe("vi phạm khả năng thay thế", () => {
  it("lớp cha thỏa lời gọi của consumer", async () => {
    const result = await saveThenRead(
      new DocumentStore(),
      sample
    );
    expect(result).toEqual(sample);
  });

  it("lớp con từ chối thao tác hợp lệ của lớp cha", async () => {
    await expect(saveThenRead(
      new ReadOnlyDocumentStore(),
      sample
    )).rejects.toThrow("Read-only store cannot save");
  });
});
~~~

Test thứ hai **chủ động chứng minh lỗi thiết kế hiện tại**: lời gọi đúng theo hợp đồng cha nhưng lớp con thất bại. Nó không có nghĩa chúng ta mong sản phẩm duy trì lỗi này. Sau khi tách interface, một archive chỉ đọc **không còn được quảng bá** là một writer.

### 7.2. Shared contract tests cho implementation có thể ghi

Để tránh test chỉ chạy riêng một class, ta viết bộ test thông qua **`DocumentWriter`**, với factory tạo implementation. Những implementation mới muốn thay thế writer có thể được thêm vào cùng danh sách.

~~~ts
// document-writer.contract.test.ts
import { describe, expect, it } from "vitest";
import {
  type DocumentWriter,
} from "./document-contract";
import {
  InMemoryDocumentStore,
} from "./in-memory-document-store";

type WriterFactory = Readonly<{
  name: string;
  create: () => DocumentWriter;
}>;

const implementations: readonly WriterFactory[] = [
  {
    name: "InMemoryDocumentStore",
    create: () => new InMemoryDocumentStore(),
  },
  // Thêm database/adapter implementation sau khi xác minh
  // cùng hợp đồng read-your-writes.
];

for (const implementation of implementations) {
  describe("DocumentWriter contract: " + implementation.name, () => {
    it("lưu rồi đọc thấy nội dung mới", async () => {
      const store = implementation.create();
      await store.save({ id: "a", content: "first" });
      expect(await store.findById("a")).toEqual({
        id: "a",
        content: "first",
      });
    });

    it("cho phép ghi đè cùng ID", async () => {
      const store = implementation.create();
      await store.save({ id: "a", content: "first" });
      await store.save({ id: "a", content: "second" });
      expect(await store.findById("a")).toEqual({
        id: "a",
        content: "second",
      });
    });

    it("cho phép nội dung rỗng", async () => {
      const store = implementation.create();
      await store.save({ id: "empty", content: "" });
      expect(await store.findById("empty")).toEqual({
        id: "empty",
        content: "",
      });
    });

    it("đọc ID chưa tồn tại trả undefined", async () => {
      const store = implementation.create();
      expect(await store.findById("missing")).toBeUndefined();
    });

    it("không chấp nhận ID rỗng", async () => {
      const store = implementation.create();
      await expect(store.save({
        id: " ",
        content: "x",
      })).rejects.toThrow();
      await expect(store.findById(" ")).rejects.toThrow();
    });
  });
}
~~~

Nếu sau này có `DatabaseDocumentStore`, đừng tự thêm vào danh sách cho đủ số lượng. Trước hết phải xác minh nó thực sự có **cùng ngữ nghĩa overwrite, cách xử lý nội dung rỗng, kết quả không tìm thấy và read-your-writes**. Nếu database chỉ cam kết eventual consistency, cần hợp đồng phù hợp hơn chứ không sửa test để bỏ qua lời hứa của `DocumentWriter`.

### 7.3. Test consumer đọc với cả writer lẫn archive

~~~ts
// document-reader.contract.test.ts
import { describe, expect, it } from "vitest";
import {
  ArchiveDocumentReader,
} from "./archive-document-reader";
import {
  InMemoryDocumentStore,
} from "./in-memory-document-store";
import { readContent } from "./document-consumers";

describe("DocumentReader consumers", () => {
  it("archive phục vụ được caller chỉ đọc", async () => {
    const reader = new ArchiveDocumentReader([
      { id: "history", content: "snapshot" },
    ]);
    expect(await readContent(reader, "history"))
      .toBe("snapshot");
    expect(await readContent(reader, "missing"))
      .toBeUndefined();
  });

  it("writer cũng phục vụ được caller chỉ đọc", async () => {
    const writer = new InMemoryDocumentStore();
    await writer.save({
      id: "current",
      content: "latest",
    });
    expect(await readContent(writer, "current"))
      .toBe("latest");
  });
});
~~~

Đây là minh chứng **thay thế phù hợp theo từng hợp đồng**: cả archive và kho ghi đều là `DocumentReader`; chỉ kho ghi là `DocumentWriter`.

### 7.4. Phải kiểm tra cả compile time và runtime

TypeScript có thể phát hiện việc một `ArchiveDocumentReader` **không có `save`** khi consumer yêu cầu `DocumentWriter`:

~~~ts
import {
  ArchiveDocumentReader,
} from "./archive-document-reader";
import { saveThenRead } from "./document-consumers";

const archive = new ArchiveDocumentReader([]);
const sample = { id: "a", content: "x" };

// Minh họa lỗi compile time, KHÔNG gọi ở runtime:
// saveThenRead(archive, sample);
// Lý do: ArchiveDocumentReader thiếu phương thức save().
~~~

Đừng cho rằng compiler có thể xác minh đầy đủ LSP. `InMemoryDocumentStore` và một class khác cùng triển khai `DocumentWriter` vẫn có thể **trả dữ liệu cũ, làm rơi ghi hoặc ném lỗi cho đầu vào hợp lệ**. Shared contract tests có tác dụng kiểm chứng những lời hứa mà kiểu không diễn đạt được.

## 8. Vi phạm tinh vi hơn: cache thay đổi ngữ nghĩa dù không ném lỗi

Một lớp con có thể giữ mọi chữ ký và luôn resolve promise nhưng vẫn không thay thế được lớp cha. Xét một kho có cache **không invalidation khi ghi**:

~~~ts
// stale-cache-before.ts
import {
  type Document,
  DocumentStore,
} from "./document-before";

export class StaleCachedDocumentStore extends DocumentStore {
  private readonly cached = new Map<
    string,
    Document | undefined
  >();

  override async findById(
    id: string
  ): Promise<Document | undefined> {
    if (this.cached.has(id)) {
      return this.cached.get(id);
    }
    const result = await super.findById(id);
    this.cached.set(id, result);
    return result;
  }
}
~~~

Mặc dù `findById` đúng type, nó trả **giá trị đã cache**. Lời gọi `save` kế thừa từ cha không xóa cache, nên consumer có thể nhận nội dung cũ sau khi ghi đè.

### 8.1. Test chuỗi trạng thái làm lộ hậu điều kiện bị phá

~~~ts
// stale-cache-before.test.ts
import { expect, it } from "vitest";
import {
  StaleCachedDocumentStore,
} from "./stale-cache-before";

it("cache sai làm yếu read-your-writes", async () => {
  const store = new StaleCachedDocumentStore();
  await store.save({ id: "a", content: "v1" });
  expect(await store.findById("a")).toEqual({
    id: "a",
    content: "v1",
  });

  await store.save({ id: "a", content: "v2" });

  // Characterization: kết quả thật đang sai hợp đồng.
  expect(await store.findById("a")).toEqual({
    id: "a",
    content: "v1",
  });
});
~~~

Test này **ghi nhận bug**, không phải test nghiệm thu mong muốn. Test hợp đồng `DocumentWriter` phải kỳ vọng `"v2"` sau lần ghi thứ hai và sẽ thất bại nếu thêm implementation cache lỗi vào danh sách factory.

### 8.2. Sửa bằng composition hay override?

Nếu cache có giá trị thật, có thể dùng **decorator** triển khai `DocumentWriter`, giữ một `DocumentWriter` bên trong và invalidation sau khi ghi. Cũng có thể sửa lớp con bằng override `save` cho đúng hợp đồng, nhưng cần xét trạng thái, transaction, race và ownership. **Composition thường làm rõ rằng cache là một chính sách bao quanh việc đọc/ghi**, không phải "một loại cơ bản khác" của document store.

Không cần quyết định mọi trường hợp đều phải bỏ inheritance. Quan trọng là test cho mọi trình tự hợp lệ của consumer. Với nhiều request đồng thời, sửa cache phải tính đến **in-flight reads, khóa, version hoặc invalidation có điều kiện**; xóa cache đơn giản sau `save` có thể chưa bảo đảm read-your-writes khi các thao tác xen kẽ.

### 8.3. Không có "eventual consistency" tự do chỉ vì backend khác

Một adapter dùng replica không đồng bộ có thể là thiết kế đúng cho API đọc có hợp đồng **eventual consistency**. Nhưng nó không được tự nhận là `DocumentWriter` ở ví dụ nếu không giữ read-your-writes sau `save`. Muốn hỗ trợ, có thể:

- Đọc lại từ primary sau ghi;
- Trả version token và cung cấp API read-after-version;
- Tách thành một interface với bảo đảm nhất quán khác;
- Hoặc chờ dữ liệu được áp dụng trước khi hoàn tất `save`, nếu phù hợp chi phí và hợp đồng.

Điều cần giữ là **ngữ nghĩa mà consumer được phép dựa vào**, không phải chọn cơ chế database cố định.

## 9. Các loại vi phạm thay thế thường khó thấy

### 9.1. Siết tiền điều kiện bằng giới hạn ngầm

`BaseExporter.export(report)` hứa xuất mọi báo cáo có schema hợp lệ, nhưng `CsvExporter` chỉ chấp nhận báo cáo dưới 1.000 dòng và ném lỗi với dữ liệu lớn. Nếu giới hạn không nằm trong hợp đồng chung, đó là **tiền điều kiện mới**.

Giải pháp không nhất thiết bắt CSV hỗ trợ vô hạn. Có thể:

- Làm rõ **giới hạn được hứa** ở interface;
- Phân tách các capability khác nhau;
- Stream dữ liệu phù hợp;
- Hoặc chỉ truyền exporter giới hạn vào use case biết giới hạn ấy và không tự nhận thay thế exporter tổng quát.

### 9.2. Làm yếu hậu điều kiện bằng kết quả giả

`PaymentProcessor.capture()` ở cha hứa trả `captured` sau khi đã xác nhận giao dịch; lớp con trả `captured` khi mới gửi yêu cầu vào queue. Type trả về có thể hoàn toàn giống, nhưng **trạng thái nghiệp vụ** đã khác.

Đặt tên `captureAsync` hoặc `submitCapture` chỉ là một phần giải pháp: cần định nghĩa `pending`, `captured`, lỗi, idempotency và thời điểm xác nhận theo hợp đồng.

### 9.3. Thay đổi hành vi lỗi

Lớp cha trả `undefined` khi không tìm thấy, lớp con ném `NotFoundError`. Caller có thể dựa vào việc thiếu dữ liệu là điều bình thường và không có `try/catch`. Thay đổi này có thể làm lỗi lan ra ngoài request.

Nhưng nếu hợp đồng cha cho phép cả hai hành vi và consumer được yêu cầu xử lý, đó không nhất thiết là vi phạm LSP. **Phải đọc lời hứa đã công bố**.

### 9.4. Thay đổi side effect ngoài dự kiến

Một `QuoteCalculator` ở cha được coi là phép tính thuần, lớp con tự động ghi database hoặc gửi email mỗi lần tính. Caller có thể gọi nhiều lần để preview và vô tình tạo giao dịch trùng. Chữ ký trả số tiền vẫn phù hợp, nhưng tác dụng phụ có thể phá hợp đồng của lời gọi thuần.

### 9.5. Thay đổi tính ổn định của dữ liệu trả về

Cha trả **bản sao độc lập**, lớp con trả tham chiếu tới collection mutable nội bộ. Caller có thể sửa kết quả và làm biến đổi state của store. Đây là lỗi ownership/aliasing dù type được khai báo `readonly` trong TypeScript.

### 9.6. Thay đổi thứ tự hoặc tính nhất quán

Cha hứa `listEvents()` sắp theo thời gian tăng dần, lớp con trả thứ tự lấy từ database không có `ORDER BY`. Consumer có thể tạo báo cáo sai dù từng event đều hợp lệ.

Với async stream, việc lớp con **phát lại, bỏ event, đổi thứ tự** có thể phá hợp đồng dù cả hai đều trả `AsyncIterable<Event>`.

## 10. Quan hệ "is-a" chưa đủ để kết luận kế thừa phù hợp

Trong ngôn ngữ đời thường, **"archive cũng là một loại document store"** nghe hợp lý. Nhưng ngữ nghĩa API mới quyết định tính thay thế: `DocumentStore` ở ví dụ nghĩa là *kho có khả năng đọc và ghi*, còn archive chỉ đọc. Nếu muốn gọi cả hai là store, có thể đặt tên khái niệm chung **`DocumentReader`** hoặc `DocumentSource`, rồi tách năng lực ghi.

Một quan hệ phân loại theo thế giới thực không nhất thiết là quan hệ **thay thế theo hợp đồng phần mềm**.

### 10.1. Ví dụ kinh điển: Square và Rectangle có setter

Nếu `Rectangle` cho phép thay chiều rộng **mà không thay chiều cao**, một `Square` buộc hai cạnh luôn bằng nhau có thể vi phạm:

~~~ts
class Rectangle {
  constructor(
    public width: number,
    public height: number
  ) {}

  setWidth(value: number): void {
    this.width = value;
  }
}

class Square extends Rectangle {
  override setWidth(value: number): void {
    this.width = value;
    this.height = value;
  }
}

function resizeWidthOnly(rectangle: Rectangle): void {
  const oldHeight = rectangle.height;
  rectangle.setWidth(10);
  if (rectangle.height !== oldHeight) {
    throw new Error("Height unexpectedly changed");
  }
}
~~~

`resizeWidthOnly(new Rectangle(4, 4))` đáp ứng kỳ vọng; `resizeWidthOnly(new Square(4, 4))` ném lỗi. Về hình học, hình vuông là hình chữ nhật. Nhưng trong **API mutable với setter độc lập**, hành vi của hình vuông không thay thế được hành vi rectangle đã hứa.

Ví dụ còn có vấn đề riêng: vì `width` và `height` là public, caller có thể gán trực tiếp làm `Square` không còn hai cạnh bằng nhau. Một thiết kế thực tế cần encapsulate state, hoặc dùng **value objects bất biến** và chia sẻ interface chỉ đọc như `Shape.area()` khi có cùng hợp đồng.

Điểm rút ra: **quan hệ tập hợp ngoài đời không tự chứng minh một quan hệ kế thừa mutable là hợp lệ**.

### 10.2. Vì sao getter-only có thể thay đổi câu chuyện?

Nếu consumer chỉ cần `area()` hoặc `getWidth(), getHeight()` và không được hứa thay riêng hai chiều, `Square` có thể đáp ứng một interface nhỏ hơn. **Tập các thao tác được công bố quyết định** lớp con có thay thế được hay không.

Do đó, điều chỉnh abstraction **về đúng năng lực** thường hiệu quả hơn thêm hàng loạt `if (instanceof Square)`.

## 11. Khi nào nên giữ inheritance?

Không phải mọi hệ phân cấp đều là code smell. Inheritance có thể phù hợp khi:

- Các lớp con thật sự giữ **cùng hợp đồng quan sát được** của lớp cha.
- Lớp cha cung cấp một **thuật toán chung hoặc invariant chung** có ý nghĩa và được bảo vệ.
- Các điểm mở rộng được thiết kế rõ: subclass thay một bước nhưng không được phá thứ tự và hậu điều kiện chung.
- Consumer có thể dùng lớp con mà không phải biết nó thuộc loại nào.
- Có **shared contract tests** hoặc bằng chứng tương đương cho các implementation được phép thay thế.
- Quan hệ phân cấp đủ ổn định, không buộc subclass override phần lớn phương thức để ném `NotSupported`.

### 11.1. Một trường hợp kế thừa hợp lý

Giả sử `AbstractPriceFormatter` đã công bố rõ `format(amountMinor)` luôn trả một chuỗi không rỗng cho mọi số nguyên an toàn và không có side effect. Một subclass thay đổi cách dùng dấu phân cách theo locale mà vẫn đáp ứng hợp đồng có thể là một extension hợp lệ.

Tuy vậy, trong nhiều dự án, một function hoặc strategy được inject có thể đơn giản hơn hẳn lớp trừu tượng. Đánh giá **giá trị của shared implementation và ranh giới thay đổi**, không chọn inheritance vì muốn tái sử dụng vài dòng code bằng mọi giá.

### 11.2. Template Method không cấp quyền phá bất biến

Trong Template Method, lớp cha quyết định trình tự và subclass override vài bước. Nếu subclass bỏ validation hoặc thay đổi hậu điều kiện khiến thuật toán chung sai, đây vẫn là vi phạm thay thế.

Các hook nên có **hợp đồng riêng**; test phải kiểm tra **kết quả ở phương thức công khai của lớp cha**, không chỉ hook. Có thể dùng `final` trong ngôn ngữ hỗ trợ, hoặc đóng gói thuật toán trong composition để hạn chế override nguy hiểm; TypeScript không có `final` built-in như một số ngôn ngữ khác.

### 11.3. Composition cũng phải giữ hợp đồng

Chuyển từ inheritance sang decorator/composition không tự giải quyết LSP. Một `CachedDocumentWriter` triển khai `DocumentWriter` nhưng trả stale data vẫn phá hợp đồng. **Quan hệ kế thừa** là nguồn tín hiệu thiết kế; **hành vi thay thế** mới là phép thử thực chất.

## 12. Lựa chọn refactoring phù hợp theo nguyên nhân

| Vấn đề được xác nhận | Kỹ thuật cân nhắc | Lợi ích | Rủi ro cần giữ |
| --- | --- | --- | --- |
| Lớp con không hỗ trợ nhiều method của cha | **Extract Interface / Interface Segregation** | Bộc lộ capability thật | Không tạo interface rộng chứa method giả |
| Kế thừa chỉ để tái dùng code | **Replace Inheritance with Delegation/Composition** | Tách tái sử dụng implementation khỏi quan hệ "is-a" | Wrapper vẫn phải giữ hợp đồng nếu implement interface |
| Method chỉ hợp lệ cho vài lớp con | **Push Down Method** hoặc interface riêng | Không hứa năng lực cho lớp không hỗ trợ | Kiểm tra consumer của API cũ |
| Thuộc tính/logic chung thực sự có cùng semantics | **Pull Up Method / Extract Superclass** có kiểm chứng | Giảm Duplicate Code | Đừng hợp nhất hai policy khác lý do thay đổi |
| Subclass cần giới hạn đầu vào khác | **Policy/capability có tên** hoặc hợp đồng khác | Caller biết giới hạn sớm | Không làm mờ lỗi bằng cast hoặc type flags |
| Subclass trả kết quả khác về độ chắc chắn | **Discriminated Union / Result type** | Bảo vệ khác biệt nghiệp vụ | Caller phải xử lý biến thể đúng |
| Bất biến phụ thuộc class cụ thể | **Encapsulate Field / Move Method** | Bảo vệ state đúng nơi | Tránh đẩy I/O hoặc policy ngoài vào entity |
| Caller phải `instanceof` nhiều kiểu con | **Tái xét abstraction** | Giảm Repeated Conditionals và Shotgun Surgery | Một số type switch có thể hợp lệ nếu là union công khai |
| Backend eventual, cha hứa read-your-writes | **Hợp đồng nhất quán riêng** hoặc chỉnh adapter | Không hứa bảo đảm sai | Cần kiểm chứng transaction và concurrency |

**Không có một công thức refactoring bắt buộc.** Nếu hai implementation thật sự giữ chung contract, chỉ cần sửa subclass có bug. Nếu abstraction cha đã hứa sai năng lực cho tất cả, tách hợp đồng có thể là điều cần thiết. Nếu quan hệ `extends` chỉ để chia sẻ helper, composition hoặc function thuần có thể rõ hơn.

## 13. Quy trình đánh giá theo người sử dụng

~~~mermaid
flowchart TD
    A["Nghi ngờ Inappropriate Inheritance"] --> B["Liệt kê consumer của kiểu cha"]
    B --> C["Viết các kỳ vọng đầu vào, kết quả, lỗi, side effect"]
    C --> D["Lập các chuỗi gọi hợp lệ"]
    D --> E["Chạy contract test cho lớp cha và lớp con"]
    E --> F{"Lớp con giữ mọi kỳ vọng của cha?"}
    F -- "Có" --> G["Giữ inheritance nếu thật sự mang giá trị"]
    F -- "Không" --> H{"Lỗi cài đặt hay khác biệt năng lực cố ý?"}
    H -- "Lỗi cài đặt" --> I["Sửa subclass, cache, invariant hoặc error mapping"]
    H -- "Khác biệt năng lực" --> J["Tách interface / composition / policy"]
    I --> K["Test regression và contract"]
    J --> L["Di chuyển consumer theo capability"]
    L --> K
    G --> M["Đánh giá coupling và chi phí kế thừa"]
    K --> M
    M --> N["Theo dõi thay đổi, lỗi và phạm vi sửa"]
~~~

### Bước 1 — Lập danh sách consumer của lớp cha

Đừng chỉ đọc lớp con. Xem controller, application service, batch job, plugin, UI adapter và test đang sử dụng lớp cha **như một hợp đồng**. Ghi lại các chuỗi gọi mà họ đang thực hiện.

### Bước 2 — Tách hợp đồng thành điều có thể kiểm chứng

Ví dụ `save`:

1. ID không rỗng và nội dung chuỗi là đầu vào hợp lệ;
2. Nội dung rỗng được chấp nhận;
3. Sau khi `save` thành công, đọc lại thấy dữ liệu đã ghi;
4. Ghi cùng ID là overwrite;
5. Đọc ID chưa tồn tại trả `undefined`;
6. Lỗi của một lần gọi không âm thầm thay dữ liệu của ID khác.

Cần xác nhận các lời hứa này **thực sự thuộc hợp đồng** của module, không chỉ suy từ một implementation hiện tại.

### Bước 3 — Phân loại các subclass

Đối với từng subclass:

- Có **không hỗ trợ** một method đã công bố không?
- Có yêu cầu input chặt hơn không?
- Có trả kết quả yếu hơn hoặc dữ liệu stale không?
- Có thay đổi phạm vi lỗi, thứ tự, side effect hoặc lifecycle không?
- Có giữ state riêng khiến consumer A ảnh hưởng B không?

Một override ném `NotSupported` có thể dễ phát hiện. Một override đọc từ cache stale, dùng timezone khác hoặc nuốt lỗi thanh toán khó phát hiện hơn.

### Bước 4 — Đặt câu hỏi "khác biệt này có phải bug?"

Nếu cache chỉ thiếu invalidation, có thể sửa implementation để giữ contract. Nếu archive vốn **không có quyền ghi theo thiết kế**, cố sửa `save` để nó giả vờ thành công là sai hơn. Khi đó phải **sửa abstraction** thay vì sửa hành vi archive.

### Bước 5 — Chọn hợp đồng tối thiểu

Với consumer chỉ cần đọc, dùng `DocumentReader`. Với consumer cần ghi và xác minh, dùng `DocumentWriter`. Tránh truyền một base class chứa mọi năng lực chỉ vì dễ đăng ký DI.

### Bước 6 — Bảo vệ public API và migration

Nếu `DocumentStore` là type đã được package ngoài sử dụng, không thể xóa class hoặc đổi `save` ngay mà không xem xét tương thích. Có thể giới thiệu interface mới, chuyển code nội bộ trước, giữ adapter tại entry cũ trong giai đoạn được kiểm soát và deprecate khi có kế hoạch.

### Bước 7 — Test và đo sau refactoring

Chạy shared contract tests theo implementation, unit tests của consumer, integration tests cho DB/cache và API/DI khi phù hợp. Với hệ phân tán, thêm test **read-after-write, concurrent writes, retry và lỗi mạng** theo bảo đảm cụ thể.

## 14. Tính nhất quán thời gian và tác dụng phụ: giới hạn của unit test

Trong ví dụ RAM, `await save()` rồi `findById()` có kết quả ngay. Nhưng kho dựa trên database, replica hoặc cache phân tán có những lựa chọn khác:

| Tình huống | Hợp đồng cần làm rõ | Test phù hợp |
| --- | --- | --- |
| Ghi vào primary, đọc từ replica | Có bảo đảm read-your-writes không? | Integration test sau ghi, dùng version token khi cần |
| Hai request ghi cùng ID | Last-write-wins, optimistic lock hay reject conflict? | Test thứ tự, version và trường hợp đồng thời |
| Queue ghi eventual | `save()` resolve nghĩa là đã nhận hay đã lưu? | Test trạng thái và thời điểm thành công |
| Cache lưu kết quả tìm kiếm | Khi ghi/overwrite có invalidation không? | Test save → read → overwrite → read, stale cache |
| Ghi thất bại giữa chừng | Có partial state? Có transaction hay retry? | Failure injection và test rollback/consistency |
| Kiểm tra quyền | `findById` có được phép đọc mọi tài liệu không? | Authorization/integration tests tại boundary |
| Timeout từ provider | Chưa biết ghi thành công hay thất bại? | Kiểm tra idempotency, trạng thái sau timeout |

**Unit test dùng `Map` không chứng minh behavior của database production.** Nếu hợp đồng cha có yêu cầu bền vững, phân quyền và nhất quán liên process, cần các phép kiểm chứng ở đúng ranh giới thật. Không nên hạ chuẩn hợp đồng chỉ vì implementation mới khó đáp ứng; hoặc phải công bố interface mới với bảo đảm khác.

### 14.1. Không nên gộp "không hỗ trợ" với "lỗi tạm thời"

Một archive không cho ghi là **thiếu năng lực có chủ đích**. Một writer không thể ghi vì database đang unavailable là **failure trong một năng lực có hỗ trợ**. Hai chuyện không giống nhau.

Nếu writer được phép ném `StorageUnavailable` khi hệ thống hỏng, việc một lớp con ném lỗi này trong ca lỗi mạng **không mặc nhiên vi phạm LSP**. Nhưng một class luôn ném `UnsupportedOperation` với mọi input hợp lệ vì **không có năng lực ghi** thì không thay thế được writer đã cam kết cung cấp chức năng đó.

### 14.2. Hợp đồng không đồng nghĩa hứa không bao giờ lỗi

Mọi I/O thực tế có thể gặp lỗi. Một interface không thể hứa "không bao giờ có exception" nếu hệ thống bên ngoài không ổn định. Điều cần định nghĩa là **tập tình huống và cách biểu diễn lỗi** mà consumer có thể xử lý hợp lý.

Một subclass không được tự thêm quy tắc hạn chế nghiệp vụ ngoài phạm vi hợp đồng, nhưng những failure mode đã được contract cho phép vẫn có thể xảy ra. Phân biệt **giới hạn chức năng** với **lỗi vận hành** để đánh giá đúng.

## 15. Khi thay thế sai tạo ra code smell khác

| Code smell | Có thể phát sinh như thế nào | Hướng xử lý |
| --- | --- | --- |
| **Repeated Conditionals** | Caller liên tục `if (instanceof ReadOnlyStore)` | Tách capability interface theo use case |
| **Shotgun Surgery** | Thêm một lớp con buộc cập nhật nhiều caller | Đặt hợp đồng đúng, giảm type switch |
| **Long Method** | Một method chứa nhiều nhánh cho các subclass đặc biệt | Đưa khác biệt vào policy hoặc kiểu kết quả phù hợp |
| **Large Class** | Base class ôm đọc, ghi, xóa, archive, audit, import/export | Interface Segregation và tách trách nhiệm |
| **Feature Envy** | Caller đọc sâu state của subclass để quyết định có gọi method hay không | Đóng gói capability, tránh lộ implementation |
| **Duplicate Code** | Các subclass sao chép validation hoặc cache nhưng khác semantics | Chia sẻ phần toán/validation thật sự giống, không gộp quy tắc khác |
| **Middle Man** | Tạo nhiều subclass chỉ forward method vì muốn reuse base | Cân nhắc composition hoặc function nhỏ |
| **Inconsistent Interfaces** | Subclass trả lỗi/null/kết quả không nhất quán | Định nghĩa hợp đồng rõ và adapter mapping |
| **Mutable Data / Global Data** | Các subclass dùng chung biến `currentTenant` hoặc cache mutable không phân vùng | Cô lập state và ownership đúng scope |

Kế thừa sai thường không chỉ gây một lỗi cục bộ. Nó đẩy tri thức "đối tượng thật là loại nào?" vào các consumer, làm giảm khả năng thay thế — điều vốn là lợi ích mà polymorphism mong đem lại.

## 16. Bằng chứng và chỉ số khi đánh giá hệ phân cấp

| Bằng chứng/chỉ số | Gợi ý điều tra | Giới hạn |
| --- | --- | --- |
| **Số override chỉ ném `NotSupported`** | Base class có quá nhiều capability không? | Một API có hỗ trợ tùy điều kiện cần được định nghĩa rõ |
| **Số điều kiện `instanceof` tại caller** | Caller có cần biết implementation để tránh lỗi? | Type guard trên union công khai đôi khi là đúng |
| **Tỷ lệ subclass phải override method của cha** | Có đang kế thừa chỉ để lấy một phần code? | Override nhiều không tự động vi phạm LSP |
| **Shared contract test failures** | Hậu điều kiện hoặc tiền điều kiện nào bị phá? | Test chỉ bao phủ trường hợp đã xây dựng |
| **Số thay đổi dây chuyền khi thêm subtype** | Polymorphism có thực sự giúp mở rộng không? | Thay đổi yêu cầu công khai có thể khiến nhiều caller phải sửa hợp lệ |
| **Co-change giữa base và các subclass** | Thay base có hay buộc sửa nhiều lớp con? | Có thể do thuật toán chung đang thay đúng mục đích |
| **Số lỗi từ stale cache, timeout, invalidation** | Có vi phạm thời điểm/nhất quán không? | Cần phân tích nguyên nhân và storage semantics |
| **Độ phức tạp fixture/test** | Test consumer có phải dựng subclass đặc thù không? | Integration test vẫn phải dựng resource thật |
| **Độ rộng public API của base** | Có method không thuộc mọi subclass? | Public API rộng vẫn có thể hợp lệ cho miền có năng lực đồng nhất |
| **Chi phí runtime khi đổi sang composition** | Có quá nhiều wrapper/cấp phát hay không? | Không suy luận chất lượng thiết kế chỉ từ benchmark |

Không có công thức "quá ba tầng kế thừa là xấu" hay "override hơn 50% thì phải xóa". Hãy dùng các chỉ báo để **chọn nơi kiểm chứng**, rồi quyết định dựa trên các consumer và hợp đồng.

### 16.1. Trước/sau trên ví dụ kho tài liệu

| Vấn đề | Trước refactor | Sau refactor |
| --- | --- | --- |
| Archive được xem như writer | Có, vì `extends DocumentStore` | Không, chỉ `implements DocumentReader` |
| Caller đọc tài liệu | Nhận class lớn với cả `save` | Nhận `DocumentReader` nhỏ |
| Caller cần ghi | Có thể nhận read-only và fail runtime | Yêu cầu `DocumentWriter` |
| Hợp đồng của `save` | Có thể bị override để ném unsupported | Chỉ implementation cam kết ghi mới nhận interface |
| Test chung | Dễ chỉ test lớp cơ sở | Có `DocumentWriter` contract tests |
| Thêm kho chỉ đọc khác | Có nguy cơ thêm nhánh subtype | Triển khai `DocumentReader` |
| Đảm bảo database thật | Chưa có | **Vẫn chưa có**; cần integration tests |

Ví dụ chứng minh **hợp đồng được đặt đúng capability** và bớt trường hợp caller phải né subtype, chứ không chứng minh hệ thống production đã đạt tính nhất quán phân tán.

## 17. Các tình huống tự đánh giá

### Tình huống A — Kho archive kế thừa kho có `save`

`ArchiveStore extends WritableStore`, override `save` để ném `ReadOnly`. Một controller nhận `WritableStore`, có lúc cần lưu bản cập nhật từ người dùng.

**Câu hỏi:** đây có phải subtype thay thế hợp lệ không?

**Gợi ý:** không nếu `WritableStore` đã cam kết ghi dữ liệu hợp lệ. Tách `Reader` và `Writer` hoặc các capability phù hợp. Không buộc controller kiểm tra `instanceof ArchiveStore`.

### Tình huống B — Giới hạn kích thước không được công bố

`BaseFileExporter` cho phép báo cáo hợp lệ bất kỳ kích thước trong giới hạn hệ thống. `MobileFileExporter` chỉ hỗ trợ tối đa 1 MB, ném lỗi với 2 MB. API vẫn `export(report): Promise<Url>`.

**Gợi ý:** subclass đã siết precondition nếu base hứa hỗ trợ 2 MB. Có thể định nghĩa giới hạn trong capability/contract khác, stream dữ liệu hoặc chỉ dùng ở consumer chấp nhận ràng buộc này. Đổi tên class không đủ sửa LSP.

### Tình huống C — Cache trả dữ liệu cũ

`CachedDocumentStore` kế thừa `DocumentStore`, override `findById`, nhưng không invalidation sau `save`. Các test chỉ gọi `save` một lần đều xanh.

**Gợi ý:** test chuỗi `save(v1) → read → save(v2) → read` sẽ phát hiện. Sửa invalidation, kiểm tra concurrency hoặc dùng decorator có contract; không coi việc cùng chữ ký là đủ.

### Tình huống D — Payment authorize và capture

`AuthorizationOnlyPayment` kế thừa `PaymentProcessor`, trong khi cha có method `capture()` được hứa sẽ hoàn tất giao dịch. Lớp con trả `success` ngay khi chỉ authorize.

**Gợi ý:** đây là hậu điều kiện yếu đi và trạng thái sai. Tách `authorize`, `capture` theo năng lực và định nghĩa trạng thái `authorized`, `captured` rõ. Cần test idempotency và lỗi thật.

### Tình huống E — Hình vuông kế thừa hình chữ nhật mutable

`Rectangle.setWidth` hứa không đổi height; `Square.setWidth` buộc height bằng width để giữ hai cạnh bằng nhau.

**Gợi ý:** vi phạm lời hứa của consumer rectangle. Có thể dùng interface hình có diện tích, value object bất biến hoặc phân cấp không có setter độc lập; không sửa bằng cách bắt caller `instanceof Square`.

### Tình huống F — Repository khác cách biểu diễn không tìm thấy

`Reader.findById` trong hợp đồng trả `undefined` khi không có dữ liệu. Adapter SQL trả `undefined`; adapter API ngoài ném `Http404`.

**Gợi ý:** adapter API cần map 404 hợp lệ sang `undefined` nếu thật sự cùng nghĩa và phù hợp chính sách bảo mật. Không map 403 hoặc timeout thành "không tồn tại" chỉ để đồng nhất.

### Tình huống G — Lớp con chỉ thêm telemetry

`MeasuredWriter` chỉ ghi metric thời gian rồi gọi `save` của cha. Hợp đồng writer không yêu cầu metric và cho phép best-effort telemetry.

**Gợi ý:** có thể thay thế nếu telemetry không làm thay đổi kết quả, lỗi hoặc thứ tự quan trọng. Nếu exporter metric ném exception làm lời gọi lưu tài liệu thất bại **sau khi đã ghi xong**, điều đó có thể phá hợp đồng; cần định nghĩa và test chính sách đo lường.

### Tình huống H — Eventual consistency bị che bởi cùng type

Lớp cha `DocumentWriter` hứa đọc lại ngay sau `save`. Lớp con dùng message queue, `save` resolve khi message được nhận, còn dữ liệu xuất hiện vài giây sau.

**Gợi ý:** cùng `Promise<void>` không làm hậu điều kiện tương đương. Có thể cần `SubmitDocumentCommand`, trả job/version token, hoặc chờ apply thành công trước khi resolve nếu muốn giữ hợp đồng.

### Tình huống I — Lớp con không mutate input, lớp cha thì sao?

`BaseNormalizer.normalize(input)` cam kết không thay object nguồn. Lớp con tối ưu bằng cách `sort` trực tiếp mảng `input.items` để tránh cấp phát.

**Gợi ý:** nếu input không được mutate là một phần contract, subclass vi phạm dù output cuối giống nhau. Test snapshot đầu vào và alias của consumer; dùng bản sao hoặc thuật toán khác khi cần.

### Tình huống J — Class con hỗ trợ nhiều hơn

`InMemoryDocumentStore` hỗ trợ thêm `count()` riêng, ngoài `findById` và `save` của writer. Các consumer nhận `DocumentWriter` không gọi `count`.

**Gợi ý:** hỗ trợ thêm method tự nó **không** phá LSP, miễn các hành vi được công bố của `DocumentWriter` vẫn đúng. Cần tránh biến `count` thành yêu cầu ngầm đối với mọi writer.

### Tình huống K — Lớp cha quá rộng nhưng mọi subclass đều "đủ method"

`BaseProvider` có `getQuote`, `reserve`, `cancel`, `track`, `refund`. Mỗi subclass implement mọi method, nhưng một số chỉ ném `UnsupportedOperation`.

**Gợi ý:** compiler được thỏa mãn nhưng interface quá rộng. Phân tách các capability thật, không hợp nhất tất cả chỉ vì cùng "provider". Chọn caller trước khi tạo interface chung.

## 18. Checklist trước khi giữ hoặc thay quan hệ kế thừa

- [ ] Đã xác định **những consumer thực sự sử dụng lớp cha** và các lời gọi họ được phép thực hiện.
- [ ] Đã viết **hợp đồng đầu vào hợp lệ, đầu ra, trạng thái, ngoại lệ và thời điểm** cho những method quan trọng.
- [ ] Đã kiểm tra lớp con có **siết precondition** ngoài hợp đồng cha không.
- [ ] Đã kiểm tra lớp con có **làm yếu postcondition** hoặc read-your-writes không.
- [ ] Đã kiểm tra **bất biến và chuỗi trạng thái** sau nhiều lời gọi.
- [ ] Đã xem lớp con có thêm lỗi mới cho **đầu vào hợp lệ** hoặc nuốt lỗi quan trọng không.
- [ ] Đã kiểm tra **mutation, aliasing, thứ tự, side effect, async và concurrency** nếu thuộc hợp đồng.
- [ ] Đã tìm những override chỉ ném `NotSupported`, các cờ capability và nhánh `instanceof` ở caller.
- [ ] Đã phân biệt **lỗi implementation** với **khác biệt năng lực có chủ đích**.
- [ ] Đã cân nhắc interface nhỏ theo consumer, composition/delegation hoặc policy trước khi tạo base class rộng hơn.
- [ ] Đã có shared contract tests được chạy qua **type/interface của consumer**, không chỉ test riêng class con.
- [ ] Đã kiểm tra boundary thật bằng integration tests khi bảo đảm liên quan DB, cache, queue hoặc API ngoài.
- [ ] Đã xem `extends` có mang **bất biến/thuật toán chung thực sự** hay chỉ để reuse code.
- [ ] Đã giữ public API/DI và kế hoạch migration nếu xóa hoặc đổi hệ phân cấp.
- [ ] Đã đánh giá hậu quả về co-change, fixture cost, số nhánh đặc biệt và khả năng mở rộng.
- [ ] Đã tránh kết luận chỉ từ tên loại, mức sâu kế thừa hoặc kết quả compiler.

### Ghi nhớ

**Một lớp con không thay thế được lớp cha chỉ vì nó được khai báo `extends` và biên dịch thành công.** Khả năng thay thế phải được đánh giá từ **những điều consumer được phép kỳ vọng**: đầu vào hợp lệ, kết quả, bất biến, ngoại lệ, tác dụng phụ và thời điểm quan sát. Khi một lớp con không có năng lực mà cha đã hứa, hãy cân nhắc **tách interface theo capability** thay vì ném `NotSupported`. Khi lớp con chỉ cài đặt sai, hãy sửa behavior và bảo vệ bằng **contract tests**. Giữ inheritance ở nơi quan hệ hành vi thật sự bền vững; dùng composition hoặc delegation khi chỉ cần tái sử dụng implementation. **Thiết kế tốt là thiết kế mà consumer không phải biết loại con để tránh lỗi.**
