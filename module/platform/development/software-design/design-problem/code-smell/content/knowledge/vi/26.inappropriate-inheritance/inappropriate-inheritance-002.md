# Phát hiện phương thức bị vô hiệu hóa hoặc ném lỗi để tránh hợp đồng của lớp cha

> **Chương:** Kế thừa không phù hợp (Inappropriate Inheritance)  
> **Trọng tâm:** Một lớp con kế thừa các phương thức mà nó **không thể thực hiện đúng hợp đồng**, rồi ghi đè để **ném “not supported”**, **không làm gì**, hoặc **trả một giá trị giả**. Bài học rèn cách đọc **lời hứa của lớp cha**, nhận diện **Refused Bequest** và nguy cơ vi phạm **Liskov Substitution Principle (LSP)**, kiểm chứng bằng test theo hành vi, rồi chọn tách capability, composition, adapter hoặc thay lại ranh giới kế thừa. Không kết luận mọi lời gọi throw hay mọi override đều là code smell.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **Inappropriate Inheritance** và **Refused Bequest** khi một lớp con phải vô hiệu hóa một phần giao diện hoặc hành vi được lớp cha công bố.
2. Phân biệt **thao tác không được lớp con hỗ trợ đối với mọi đầu vào hợp lệ** với **lỗi miền có điều kiện** được hợp đồng chung cho phép, chẳng hạn tài liệu đã khóa, quyền thiếu hoặc backend tạm mất kết nối.
3. Đọc hợp đồng theo **tiền điều kiện, hậu điều kiện, bất biến, lỗi và tác dụng phụ**; kiểm tra khả năng dùng một lớp con ở vị trí nhận lớp cha mà vẫn giữ kỳ vọng hợp lệ.
4. Nhận diện override **throw**, **no-op**, **trả null/false mặc định**, **giấu lỗi**, **gọi super rồi hủy kết quả**, hoặc sửa dữ liệu sai chỉ để tránh một nghĩa vụ không phù hợp.
5. Chọn thay đổi đủ nhỏ: **Extract Interface**, **Interface Segregation**, **Replace Inheritance with Delegation/Composition**, **Move Method**, **Adapter**, **State/Policy** hoặc giữ kế thừa khi có hợp đồng đúng.
6. Bảo vệ hành vi bằng **contract tests, regression tests, kiểm tra caller, lỗi, state, concurrency và public API**, thay vì xóa method rồi coi refactor đã hoàn tất.

## 1. Khi lớp con “từ chối” một phần khả năng của lớp cha

Một quan hệ kế thừa thường mang ý nghĩa: **nếu hàm nhận đối tượng kiểu cha, nó có thể sử dụng đối tượng kiểu con thông qua hợp đồng của cha**.

~~~typescript
abstract class DocumentStore {
  abstract get(id: string): Promise<DocumentSnapshot | null>;
  abstract put(document: DocumentSnapshot): Promise<void>;
  abstract remove(id: string): Promise<void>;
}
~~~

Nếu **DocumentStore** hứa rằng thao tác **put** hợp lệ sẽ lưu nội dung và **remove** thành công sẽ làm tài liệu không còn trong kho, một lớp con **ReadOnlyDocumentStore** có vấn đề khi nó phải làm như sau:

~~~typescript
class ReadOnlyDocumentStore extends DocumentStore {
  async get(id: string): Promise<DocumentSnapshot | null> {
    // Đọc từ kho lưu trữ...
    throw new Error("Example only");
  }

  async put(_document: DocumentSnapshot): Promise<void> {
    throw new Error("Unsupported operation");
  }

  async remove(_id: string): Promise<void> {
    // Không làm gì, nhưng Promise vẫn hoàn thành thành công!
  }
}
~~~

Đoạn trên chỉ dùng để nhìn ra mùi thiết kế, không phải implementation hoàn chỉnh. Với một consumer nhận **DocumentStore**, chữ ký phương thức nói rằng cả **đọc, ghi, xóa** đều là năng lực được công bố. Thực tế lớp con **không có năng lực ghi/xóa**:

- **put** luôn từ chối bất kể đầu vào hợp lệ đến đâu.
- **remove** báo hoàn tất nhưng không xóa, tạo **thành công giả**.
- Caller không thể suy ra điều đó từ kiểu **DocumentStore** và có thể bị lỗi runtime hoặc sai lệch dữ liệu.

Đây là ví dụ điển hình của **Refused Bequest**: lớp con không muốn hoặc không thể nhận một số “di sản” hành vi/giao diện của lớp cha, nhưng vẫn bị ràng buộc bởi quan hệ kế thừa.

### 1.1. Code smell nằm ở mâu thuẫn giữa kiểu và hợp đồng

Từ khóa **extends** không tự sai. Vấn đề là **lớp con tuyên bố thuộc nhóm có một năng lực nhưng không thực hiện được năng lực đó theo cùng quy tắc**.

| Dấu hiệu | Khả năng gây hại | Vì sao cần kiểm chứng |
| --- | --- | --- |
| Override luôn **throw "NotSupported"** đối với input hợp lệ. | Khách hàng của lớp cha gặp lỗi bất ngờ khi thay implementation. | Có phải method cha thật sự hứa hỗ trợ thao tác? |
| Override rỗng (**no-op**) cho một command. | Caller tin state đã đổi nhưng thực tế không đổi. | No-op có được hợp đồng cho phép không? |
| Override trả **false/null/[]** thay vì tính đúng kết quả. | Consumer hiểu là kết quả nghiệp vụ hợp lệ. | Sentinel có nghĩa chính thức hay chỉ giấu thiếu năng lực? |
| Override gọi **super** rồi cố tình bỏ/hủy tác dụng. | Hành vi thực khác hợp đồng cha và side effect khó thấy. | Có lý do miền và test hay chỉ tránh một nghĩa vụ? |
| Class con phải thêm flag **supported=false** cho phần lớn phương thức. | Một interface đang mang nhiều capability không cùng tồn tại. | Có thể tách thành các hợp đồng nhỏ hơn không? |
| Caller liên tục **instanceof** rồi tránh gọi method. | Caller đang bù lỗ hổng khả năng thay thế. | Có phân chia trách nhiệm đúng hay không? |

### 1.2. Không phải mọi override ném lỗi đều vi phạm

~~~typescript
class Account {
  withdraw(amountVnd: number): void {
    if (amountVnd <= 0) throw new Error("Invalid amount");
    if (!this.hasSufficientFunds(amountVnd)) {
      throw new Error("Insufficient funds");
    }
    // Cập nhật số dư theo hợp đồng.
  }
}
~~~

Ở ví dụ này, **Invalid amount** và **Insufficient funds** là những lỗi có điều kiện của một thao tác **withdraw được hỗ trợ**. Nếu các trường hợp ấy **đã thuộc hợp đồng** mà caller biết và xử lý, việc throw là hợp lệ.

Trái lại, một lớp con **ReadOnlyAccount** luôn throw **Unsupported withdrawal** với mọi amount dương, mọi trạng thái hợp lệ, mọi caller được cấp quyền, đang **không cung cấp** năng lực mà kiểu cha công bố.

**Câu hỏi chính không phải “có throw không?” mà là “đối tượng có thể thực hiện đúng một lời gọi hợp lệ trong hoàn cảnh mà hợp đồng cha cam kết không?”**

## 2. Đọc hợp đồng cha trước khi gọi một override là code smell

Một chữ ký như **remove(id): Promise<void>** chỉ thể hiện **dạng gọi**, chưa biểu đạt đầy đủ hậu điều kiện. Để nhận diện kế thừa không phù hợp, cần xác định **hợp đồng hành vi**.

### 2.1. Bốn phần cần ghi lại

| Thành phần hợp đồng | Câu hỏi | Ví dụ ở DocumentStore |
| --- | --- | --- |
| **Tiền điều kiện (precondition)** | Khi nào caller được phép thực hiện? | ID hợp lệ; caller có quyền; tài liệu ở trạng thái cho phép xóa. |
| **Hậu điều kiện (postcondition)** | Nếu gọi thành công thì điều gì đúng? | **remove(id)** hoàn thành thì **get(id)** trả null trong cùng mô hình kho ở ví dụ. |
| **Bất biến (invariant)** | Điều gì phải luôn được giữ? | Không trả snapshot tham chiếu mutable nội bộ; ID của tài liệu nhất quán. |
| **Lỗi/tác dụng phụ** | Lỗi nào được phép? Khi nào data thay đổi? | Lỗi quyền, lỗi storage, lỗi xung đột được xử lý theo contract; không báo thành công nếu chưa xóa. |

Khi lớp con ghi đè **remove** thành một **no-op** nhưng vẫn resolve thành công, nó **làm yếu hậu điều kiện**: caller có thể thấy tài liệu vẫn còn sau thao tác được báo hoàn tất.

Khi lớp con luôn từ chối **put** vì “read only”, nó **thêm một hạn chế toàn cục** mà loại **DocumentStore** không công bố như một capability tùy chọn.

### 2.2. Nguyên lý thay thế Liskov (LSP) trong ngữ cảnh bài

Về trực giác: **nếu mã đúng khi làm việc với một đối tượng kiểu cha qua hợp đồng của nó, thay bằng lớp con không được phá các kỳ vọng hợp lệ đó**.

Những ý cần giữ:

1. Lớp con không được **đòi hỏi tiền điều kiện mạnh hơn** một cách không được hợp đồng cha cho phép.
2. Lớp con không được **hứa hậu điều kiện yếu hơn** khi báo thành công.
3. Lớp con phải giữ những **bất biến chung** mà consumer của lớp cha dựa vào.
4. Cách báo lỗi và những tác dụng phụ quan sát được phải tuân theo **hợp đồng**, không chỉ biên dịch đúng.

Đây là heuristic về **subtyping theo hành vi**, không có nghĩa mọi lớp con phải triển khai cùng thuật toán hoặc có cùng hiệu năng. Một **InMemoryDocumentStore** và **DatabaseDocumentStore** có thể khác cách lưu, độ trễ, retry, nhưng cùng thực hiện **get/put/remove** đúng contract đã định nghĩa cho phạm vi hỗ trợ.

### 2.3. TypeScript không kiểm chứng LSP về hành vi

~~~typescript
class FakeSuccessStore extends DocumentStore {
  async get(_id: string) { return null; }
  async put(_document: DocumentSnapshot) {
    // TypeScript cho phép: Promise<void> vẫn hoàn thành.
  }
  async remove(_id: string) {
    // No-op cũng thỏa chữ ký, nhưng phá hậu điều kiện.
  }
}
~~~

TypeScript có thể kiểm tra kiểu, override và cấu trúc thành viên; nó **không chứng minh** rằng method lưu/xóa thật sự thay đổi dữ liệu. **override** (với cấu hình compiler phù hợp) giúp kiểm tra method đang ghi đè method cha, chứ không bảo đảm hợp đồng runtime.

Vì vậy cần **test dùng chung theo contract**, test hành vi thực của từng implementation và rà cấu trúc phụ thuộc.

## 3. Phân biệt lỗi hợp lệ với hành vi “từ chối di sản”

| Tình huống | Có nhất thiết là Inappropriate Inheritance? | Phân tích |
| --- | --- | --- |
| **put** từ chối document có ID trống theo validation của cha. | Không. | Tiền điều kiện chung không được đáp ứng. |
| **remove** bị từ chối khi caller không có quyền, và cha đã công bố yêu cầu quyền. | Không tự là smell. | Lỗi thuộc hợp đồng bảo mật; thao tác vẫn được hỗ trợ khi đủ điều kiện. |
| **get** throw khi database mất kết nối. | Không tự là smell. | Lỗi hạ tầng có thể xảy ra ở mọi implementation, cần contract xử lý. |
| **put** của ReadOnlyStore luôn throw cho mọi document hợp lệ, mọi quyền hợp lệ. | Đáng nghi rất mạnh. | Lớp con không cung cấp capability ghi mà kiểu cha đang hứa. |
| **remove** của ReadOnlyStore resolve nhưng dữ liệu vẫn còn. | Vi phạm nếu hậu điều kiện cha hứa đã xóa. | Thông báo thành công giả gây hậu quả nguy hiểm hơn throw rõ ràng. |
| **remove** document không tồn tại là no-op và trả thành công. | Có thể hợp lệ. | Hợp đồng xóa **idempotent** có thể cho phép trạng thái đã vắng mặt. |
| **send** của NullNotifier không gửi thực và theo contract chỉ cần “không gây side effect”. | Có thể hợp lệ. | No-op được công bố và consumer không được hứa đã phát thông báo thực. |
| Một subclass trả null với input chưa có dữ liệu và cha cho phép null. | Có thể hợp lệ. | Null là kết quả miền, không phải cách trốn khỏi tính toán. |
| Một parser subclass không hỗ trợ grammar mà parser base hứa hỗ trợ mọi input hợp lệ. | Đáng nghi. | Đã thu hẹp miền input của parser theo hướng consumer không dự đoán. |

### 3.1. “Read-only” là trạng thái hay một capability khác?

Cùng chữ **read-only** có thể chỉ những điều rất khác:

- Một tài liệu đang bị khóa: **store vẫn có năng lực ghi**, nhưng policy hiện tại không cho phép sửa tài liệu ấy.
- Một kết nối storage mất quyền ghi: **store có thể hỗ trợ ghi theo contract**, nhưng sự cố quyền hạ tầng khiến lời gọi thất bại.
- Một archive **được thiết kế chỉ đọc từ đầu**: nó không thể và không có ý định cung cấp **put/remove**.

Trường hợp thứ ba mới là ví dụ phù hợp cho việc **không nên kế thừa interface gồm đầy đủ thao tác ghi/xóa**. Hai trường hợp đầu cần model trạng thái/lỗi/ủy quyền phù hợp, không tự động tạo một subtype chỉ để từ chối lời gọi.

### 3.2. Một no-op hợp lệ không được hứa điều không thực hiện

Một event handler mặc định không làm gì có thể đúng nếu contract nói **“hook tùy chọn khi sự kiện xảy ra”**. Một method **remove** lại có thể mang nghĩa **xóa và xác nhận**. Cùng thân method rỗng nhưng ý nghĩa thiết kế khác nhau.

Nếu contract cho phép không làm gì mà vẫn đúng (ví dụ xóa một ID vốn đã vắng mặt), cần test theo **trạng thái cuối**, không chỉ theo số lệnh đã chạy.

## 4. Ví dụ xuyên suốt: kho tài liệu chỉ đọc bị buộc kế thừa quyền ghi

Giả sử nền tảng học tập có kho tài liệu gồm:

- **Kho nội bộ có thể sửa:** đọc, lưu và xóa tài liệu.
- **Kho archive chỉ đọc:** đọc snapshot tài liệu đã lưu lịch sử; không cho ghi hay xóa.

Đây là hai năng lực **khác nhau có chủ đích**. Vấn đề phát sinh khi cả hai đều phải kế thừa một base class hứa **đọc, ghi và xóa**.

### 4.1. Hợp đồng minh họa cần giữ khi refactoring

1. Một tài liệu có **id**, **body** và **version**; giả định input đã được validation về ID, version và kích thước body.
2. **get(id)** trả **bản sao** tài liệu hoặc null nếu không tồn tại.
3. **put(document)** trên kho ghi được sẽ lưu snapshot; sau khi hoàn thành thành công, **get(id)** trả cùng các field vừa lưu.
4. **remove(id)** trên kho xóa được sẽ làm tài liệu vắng mặt sau khi hoàn thành. Xóa ID đã vắng mặt có thể thành công theo semantics **idempotent** của ví dụ.
5. **Kho archive** chỉ hỗ trợ **get**, bảo toàn dữ liệu nguồn; không có nghiệp vụ ghi/xóa.
6. Bài dùng bộ nhớ trong một process để minh họa; không mô hình hóa database transaction, concurrency giữa process, eventual consistency, authorization hay lỗi mạng.
7. Với storage thật, hậu điều kiện thành công và mức nhất quán **phải được xác nhận theo API**; không giả định mọi remote store cho phép read-after-write ngay tức thì.

Những giả định này là **hợp đồng học thuật cụ thể**, không phải mô tả mọi hệ thống lưu trữ thực tế.

### 4.2. Các kiểu dữ liệu

~~~typescript
type DocumentSnapshot = Readonly<{
  id: string;
  body: string;
  version: number;
}>;

const seedDocument: DocumentSnapshot = {
  id: "lesson-42",
  body: "# Bài học",
  version: 1
};
~~~

**Readonly<T>** trong TypeScript ngăn một số thao tác gán qua reference có kiểu đó; nó **không tự clone hay đóng băng object trong runtime**. Hai kho dưới đây copy dữ liệu khi lưu và đọc để tránh cho caller sửa giá trị đang giữ thông qua alias.

### 4.3. Trước refactoring: base class hứa quá nhiều

~~~typescript
abstract class DocumentStoreBefore {
  abstract get(id: string): Promise<DocumentSnapshot | null>;
  abstract put(document: DocumentSnapshot): Promise<void>;
  abstract remove(id: string): Promise<void>;
}

class MutableDocumentStoreBefore extends DocumentStoreBefore {
  private readonly data = new Map<string, DocumentSnapshot>();

  async get(id: string): Promise<DocumentSnapshot | null> {
    const doc = this.data.get(id);
    return doc ? { ...doc } : null;
  }

  async put(doc: DocumentSnapshot): Promise<void> {
    this.data.set(doc.id, { ...doc });
  }

  async remove(id: string): Promise<void> {
    this.data.delete(id);
  }
}

class ArchivedDocumentStoreBefore extends DocumentStoreBefore {
  constructor(
    private readonly data: ReadonlyMap<string, DocumentSnapshot>
  ) {
    super();
  }

  async get(id: string): Promise<DocumentSnapshot | null> {
    const doc = this.data.get(id);
    return doc ? { ...doc } : null;
  }

  async put(_doc: DocumentSnapshot): Promise<void> {
    throw new Error("Unsupported operation: archive is read-only");
  }

  async remove(_id: string): Promise<void> {
    // Bị vô hiệu hóa để phù hợp yêu cầu "archive không thể xóa".
    // Nhưng method vẫn hoàn thành như thể đã xóa.
  }
}
~~~

**Hai kiểu con đều biên dịch** vì cùng cung cấp chữ ký method theo lớp cha. Nhưng chỉ MutableDocumentStoreBefore thực hiện đúng toàn bộ contract. ArchivedDocumentStoreBefore thực chất chỉ là **DocumentReader**, không phải một **DocumentStore** đọc/ghi/xóa.

### 4.4. Lỗi hiển lộ ở consumer của lớp cha

~~~typescript
async function replaceDocumentBefore(
  store: DocumentStoreBefore,
  document: DocumentSnapshot
): Promise<void> {
  await store.put(document);
  // Consumer kỳ vọng put thành công thì document đã được lưu.
}

async function deleteDocumentBefore(
  store: DocumentStoreBefore,
  id: string
): Promise<void> {
  await store.remove(id);
  // Consumer kỳ vọng id đã vắng mặt.
}
~~~

Nếu truyền MutableDocumentStoreBefore, hai use case đúng theo giả định. Nếu truyền ArchivedDocumentStoreBefore:

- **replaceDocumentBefore** nhận rejection **Unsupported operation** ngay cả khi document hợp lệ.
- **deleteDocumentBefore** hoàn tất **không lỗi** nhưng tài liệu archive vẫn tồn tại.

Loại phương thức và tên lớp cha đã làm người gọi tin rằng cả hai implementation có cùng năng lực. Trước khi sửa, cần xác minh một lần nữa **lời hứa của lớp cha**: nếu hợp đồng thật đã ghi “put/remove có thể không được hỗ trợ, hãy kiểm tra capability trước”, đó là một API khác và nhận định về LSP cũng phải thay đổi. Trong bài, hợp đồng được giả định **hứa đủ ba thao tác**.

### 4.5. Sơ đồ nguy cơ

~~~mermaid
flowchart TD
  A["DocumentStoreBefore\nget + put + remove"] --> B["MutableDocumentStoreBefore"]
  A --> C["ArchivedDocumentStoreBefore"]
  B --> D["get / put / remove đúng hợp đồng"]
  C --> E["get được"]
  C --> F["put luôn throw"]
  C --> G["remove no-op báo thành công giả"]
  H["Caller nhận DocumentStoreBefore"] --> A
  G --> I["Dữ liệu vẫn còn sau lời gọi xóa thành công"]
~~~

Vấn đề chính không phải số method trong lớp con, mà là **kiểu cha công bố khả năng không có ở subclass**.

## 5. Viết test để nhìn thấy lỗi trước khi thay cấu trúc

### 5.1. Test chứng minh sự bất tương thích

~~~typescript
// Jest/Vitest. Test dựa trên lớp ở mục 4.
describe("inheritance that refuses write/delete behavior", () => {
  it("allows mutable store to fulfill the parent contract", async () => {
    const store: DocumentStoreBefore =
      new MutableDocumentStoreBefore();

    await store.put(seedDocument);
    expect(await store.get(seedDocument.id))
      .toEqual(seedDocument);

    await store.remove(seedDocument.id);
    expect(await store.get(seedDocument.id)).toBeNull();
  });

  it("archive rejects a valid put from a parent-typed caller", async () => {
    const archive: DocumentStoreBefore =
      new ArchivedDocumentStoreBefore(new Map());

    await expect(archive.put(seedDocument))
      .rejects.toThrow("Unsupported operation");
  });

  it("archive silently ignores remove although caller sees success", async () => {
    const archive: DocumentStoreBefore =
      new ArchivedDocumentStoreBefore(
        new Map([[seedDocument.id, seedDocument]])
      );

    await archive.remove(seedDocument.id);

    // Đáng lẽ null theo hợp đồng DocumentStoreBefore,
    // nhưng archive vẫn trả tài liệu.
    expect(await archive.get(seedDocument.id))
      .toEqual(seedDocument);
  });
});
~~~

Test thứ ba là **test tái hiện triệu chứng**, không phải test xác nhận một hợp đồng tốt: nó mô tả sự thật **đang sai** của mã cũ. Sau refactor, archive không còn được đưa vào **consumer yêu cầu remove**, nên không cần giữ “no-op delete” như một yêu cầu đúng.

### 5.2. Đọc trạng thái cuối thay vì chỉ test không throw

~~~typescript
// Kiểm tra yếu:
await expect(store.remove(id)).resolves.toBeUndefined();

// Kiểm tra theo hậu điều kiện ở kho đồng bộ của ví dụ:
await store.remove(id);
expect(await store.get(id)).toBeNull();
~~~

Test yếu chỉ chứng minh Promise resolve; một no-op vẫn đạt. Test thứ hai kiểm tra **kết quả được cam kết**. Với backend eventual consistency, phải định nghĩa trạng thái quan sát được và test theo chính sách nhất quán thật, không áp rập khuôn read-after-write.

### 5.3. Phân biệt test lỗi hợp lệ và test capability bị thiếu

Một store ghi được có thể throw vì **document invalid**, **no permission**, **version conflict** hoặc **storage unavailable**. Nếu lỗi nằm trong hợp đồng, đó là đường cần test, không phải lý do để loại store khỏi kiểu chung.

Trường hợp archive **không thể cung cấp put/remove trong bất kỳ điều kiện hợp lệ nào** lại cho thấy capability đã bị khai báo sai.

## 6. Chẩn đoán từ code và từ hành vi của caller

### 6.1. Các mẫu override đáng đọc kỹ

~~~typescript
override put(_doc: DocumentSnapshot): Promise<void> {
  throw new Error("Not implemented");
}

override remove(_id: string): Promise<void> {
  return Promise.resolve(); // no-op
}

override canUpdate(_id: string): boolean {
  return false; // có thể là quy tắc thực, cũng có thể che capability
}
~~~

**Không kết luận tự động từ pattern**. Với mỗi method cần xem:

1. Lớp cha **hứa** gì trong comment/test/API?
2. Giá trị **false** là kết quả hợp lệ của query hay lớp con luôn trả false để khỏi xử lý?
3. Lỗi **Not implemented** là tạm thời trong code chưa hoàn thành hay là thiết kế read-only cố định?
4. Có consumer nào tin rằng lời gọi thành công nghĩa là state đã đổi không?
5. Có ràng buộc **quyền hoặc trạng thái** thuộc contract chung không?

### 6.2. Mã caller phải kiểm tra kiểu con

~~~typescript
async function maybeDelete(
  store: DocumentStoreBefore,
  id: string
): Promise<void> {
  if (store instanceof ArchivedDocumentStoreBefore) {
    return; // Caller biết subclass và tự tránh method của cha.
  }
  await store.remove(id);
}
~~~

Việc **instanceof** không tự sai: ở boundary để phân loại implementation, nó có thể hợp lý. Nhưng nếu nhiều use case nhận **DocumentStoreBefore** rồi đều phải tránh archive trước khi gọi **remove**, kiểu cha không còn diễn đạt đúng năng lực mà use case cần.

Một dấu hiệu tương tự là **try/catch** chỉ để bỏ qua **UnsupportedOperationError**:

~~~typescript
try {
  await store.put(document);
} catch (error) {
  if (isUnsupportedOperation(error)) {
    // Lờ đi và tiếp tục như lưu thành công.
  } else {
    throw error;
  }
}
~~~

Đoạn trên là **phác thảo phản ví dụ**: **isUnsupportedOperation** phải được định nghĩa trong hệ thống thật. Vấn đề là caller đang **dùng lỗi làm phép dò capability** rồi **coi việc không lưu là thành công**, có thể làm sai use case. Nếu một thao tác là tùy chọn theo contract, cần chính sách explicit về kết quả không được hỗ trợ và hành vi tiếp theo.

### 6.3. Hành vi bị bỏ qua chứ không phải method bị thiếu

Một subclass có thể không override method, nhưng gọi method kế thừa rồi cố tình đảo kết quả, sửa state trở lại hoặc trả một object “thành công” không đúng. Vẫn có thể là Refused Bequest nếu **hợp đồng chung bị phá**, dù không có chữ **NotSupported** nào.

### 6.4. Số lượng override chỉ là manh mối

Một subclass override nhiều method **vì thay thuật toán** mà vẫn giữ hợp đồng có thể hoàn toàn tốt. Một subclass override **một** method quan trọng để no-op có thể rất nguy hiểm nếu method đó là **confirmPayment**, **deletePersonalData**, **releaseLock** hoặc **auditEvent**.

Đánh giá theo **mức độ quan trọng của hậu điều kiện**, không theo số override.

## 7. Phương án refactoring: tách các năng lực được hứa

Với archive chỉ đọc, một quan hệ kế thừa **DocumentStore** toàn năng là abstraction sai. Các consumer thực tế cần những capability nhỏ:

~~~typescript
interface DocumentReader {
  get(id: string): Promise<DocumentSnapshot | null>;
}

interface DocumentWriter {
  put(document: DocumentSnapshot): Promise<void>;
}

interface DocumentRemover {
  remove(id: string): Promise<void>;
}
~~~

Chọn tách **Reader/Writer/Remover** ở đây vì các use case **đọc**, **lưu**, **xóa** được sử dụng độc lập. Không bắt buộc mọi ứng dụng phải tách tới ba interface: nếu ghi và xóa luôn là một capability thống nhất, một **MutableDocumentStore** hoặc **DocumentCommands** có thể phù hợp hơn. Ranh giới phải theo **nhu cầu thay thế thực**.

### 7.1. Kho ghi được hỗ trợ ba năng lực

~~~typescript
class InMemoryDocumentStore
  implements DocumentReader, DocumentWriter, DocumentRemover {
  private readonly data = new Map<string, DocumentSnapshot>();

  async get(id: string): Promise<DocumentSnapshot | null> {
    const doc = this.data.get(id);
    return doc ? { ...doc } : null;
  }

  async put(document: DocumentSnapshot): Promise<void> {
    this.data.set(document.id, { ...document });
  }

  async remove(id: string): Promise<void> {
    this.data.delete(id);
  }
}
~~~

Class này **có đủ cả ba capability** nên consumer có thể dùng nó ở nơi yêu cầu đọc, ghi hoặc xóa. Nếu thực tế dùng DB có transaction, cần bổ sung consistency, versioning, authorization và lỗi theo contract; không suy từ ví dụ in-memory rằng mọi backend thực hiện đúng ngay lập tức.

### 7.2. Kho archive chỉ hỗ trợ đọc

~~~typescript
class ArchivedDocumentReader implements DocumentReader {
  private readonly data: ReadonlyMap<string, DocumentSnapshot>;

  constructor(source: ReadonlyMap<string, DocumentSnapshot>) {
    // Snapshot ngay khi tạo: không giữ mảng/map/object mutable từ caller.
    this.data = new Map(
      [...source].map(([id, doc]) => [id, { ...doc }])
    );
  }

  async get(id: string): Promise<DocumentSnapshot | null> {
    const doc = this.data.get(id);
    return doc ? { ...doc } : null;
  }
}
~~~

Kho này **không có put/remove**. Nó không cần ghi đè method để throw hoặc no-op; nó chỉ hiện thực capability được thiết kế đúng.

**Đây là bước giảm rủi ro quan trọng:** một hàm cần xóa không thể nhận **ArchivedDocumentReader** như một **DocumentRemover** qua type checking bình thường, thay vì chỉ phát hiện lỗi khi đã chạy.

### 7.3. Các use case yêu cầu đúng năng lực

~~~typescript
async function loadDocument(
  reader: DocumentReader,
  id: string
): Promise<DocumentSnapshot | null> {
  return reader.get(id);
}

async function saveDocument(
  writer: DocumentWriter,
  document: DocumentSnapshot
): Promise<void> {
  await writer.put(document);
}

async function deleteDocument(
  remover: DocumentRemover,
  id: string
): Promise<void> {
  await remover.remove(id);
}
~~~

**loadDocument** có thể dùng với InMemoryDocumentStore **hoặc** ArchivedDocumentReader. **saveDocument** và **deleteDocument** chỉ nhận đối tượng **đáp ứng capability tương ứng**.

Hàm query chỉ cần đọc không phải phụ thuộc một interface có cả xóa. Use case cần lưu và kiểm tra lại có thể nhận **DocumentReader & DocumentWriter**; không phải đưa cả lớp toàn năng vào mọi nơi cho tiện.

### 7.4. Sơ đồ capability sau refactor

~~~mermaid
flowchart TD
  R["DocumentReader\nget"] --> M["InMemoryDocumentStore"]
  R --> A["ArchivedDocumentReader"]
  W["DocumentWriter\nput"] --> M
  D["DocumentRemover\nremove"] --> M
  Q["LoadDocument"] --> R
  S["SaveDocument"] --> W
  X["DeleteDocument"] --> D
  A --> C["Không có method put/remove giả"]
~~~

Đồ thị này diễn đạt **khả năng mỗi implementation thực sự cung cấp**, thay vì buộc mọi lớp nằm dưới một base class với các method không dùng được.

### 7.5. TypeScript chặn sai capability ở compile time, nhưng không chứng minh semantics

~~~typescript
const archiveReader: DocumentReader =
  new ArchivedDocumentReader(new Map());

await loadDocument(archiveReader, "lesson-42");

// Ví dụ này chỉ dùng để minh họa lỗi kiểu, không chạy:
// @ts-expect-error DocumentReader không có put()
await saveDocument(archiveReader, seedDocument);
~~~

Khi chạy type checker, dòng có **@ts-expect-error** được đánh dấu vì **DocumentReader** không đáp ứng **DocumentWriter**. Nếu muốn đưa vào tài liệu minh họa thuần, không copy dòng gọi sai vào chương trình sản phẩm.

**Giới hạn quan trọng:** TypeScript dùng structural typing, không biết method **put** thật sự ghi. Một class có method đúng chữ ký nhưng làm no-op **vẫn có thể lọt qua**. Vì vậy cần **contract tests** và review.

## 8. Test sau refactor: capability đúng với hành vi

### 8.1. Test các use case

~~~typescript
describe("document capabilities after inheritance refactoring", () => {
  it("supports read, save and delete in mutable storage", async () => {
    const store = new InMemoryDocumentStore();

    await saveDocument(store, seedDocument);
    expect(await loadDocument(store, seedDocument.id))
      .toEqual(seedDocument);

    await deleteDocument(store, seedDocument.id);
    expect(await loadDocument(store, seedDocument.id))
      .toBeNull();
  });

  it("supports archived reads without advertising writes", async () => {
    const archive = new ArchivedDocumentReader(
      new Map([[seedDocument.id, seedDocument]])
    );

    expect(await loadDocument(archive, seedDocument.id))
      .toEqual(seedDocument);
    expect(await loadDocument(archive, "unknown")).toBeNull();
  });

  it("does not expose a mutable alias to archived input", async () => {
    const source = new Map<string, DocumentSnapshot>([
      [seedDocument.id, seedDocument]
    ]);
    const archive = new ArchivedDocumentReader(source);

    source.set(seedDocument.id, {
      id: seedDocument.id,
      body: "changed outside",
      version: 2
    });

    expect(await archive.get(seedDocument.id))
      .toEqual(seedDocument);
  });

  it("returns a fresh document snapshot", async () => {
    const store = new InMemoryDocumentStore();
    await store.put(seedDocument);

    const first = await store.get(seedDocument.id);
    const second = await store.get(seedDocument.id);

    expect(first).toEqual(second);
    expect(first).not.toBe(second);
  });
});
~~~

Test sau refactor xác nhận:

- Kho có thể sửa đáp ứng **get/put/remove**.
- Archive đáp ứng **get** và không có lời hứa giả về ghi/xóa.
- Giá trị đầu vào và kết quả đọc không rò tham chiếu mutable nội bộ theo cấu trúc **DocumentSnapshot** phẳng của ví dụ.

Với object lồng nhiều cấp, copy bằng **{...doc}** chỉ là **shallow copy**; cần thay chiến lược ownership nếu domain cho phép nested mutable values.

### 8.2. Viết contract test dùng chung cho đúng capability

Một nhóm test **DocumentReader** có thể được chạy với **cả hai loại kho** để kiểm tra đọc đúng và không tìm thấy trả null. Nhóm test **DocumentWriter/DocumentRemover** chỉ chạy với những implementation tuyên bố hỗ trợ ghi/xóa.

Không áp **toàn bộ test ghi/xóa** lên archive rồi thêm ngoại lệ “archive được phép throw”. Làm vậy biến một hợp đồng hứa điều không thực hiện được thành một **hợp đồng mơ hồ**.

### 8.3. Phải kiểm tra state, không chỉ kết quả của Promise

~~~typescript
// Sai về mặt test contract: no-op vẫn vượt qua.
await expect(store.remove(id)).resolves.toBeUndefined();

// Theo hợp đồng in-memory: sau khi báo thành công, id không còn.
await store.remove(id);
expect(await store.get(id)).toBeNull();
~~~

Với side effect thực như ghi database, phát sự kiện hay giải phóng lock, cần test đúng **điểm cam kết**, khả năng lặp và khi lỗi xảy ra. Không cho rằng **Promise<void> thành công** tự chứng minh hành động đã hoàn tất.

### 8.4. Không dùng test “kế thừa” để ép tất cả lớp hỗ trợ mọi thao tác

Một test như **for (const store of everyStore) { await store.put(doc) }** vốn sai nếu nhóm everyStore chứa cả read-only archive. Đầu tiên cần phân loại các implementation theo **capability mà chúng công bố**, rồi test đúng lời hứa.

Điều này không phải **bỏ qua test khó**, mà là sửa **loại trừu tượng** để các phép thử diễn đạt đúng thiết kế.

## 9. Các cách refactor khác: không có một mẫu bắt buộc

| Tình huống | Giải pháp có thể phù hợp | Vì sao | Rủi ro cần tránh |
| --- | --- | --- | --- |
| Base class có quá nhiều method, subclasses không hỗ trợ hết. | **Extract Interface / Interface Segregation**. | Mỗi consumer chỉ yêu cầu capability cần thiết. | Tạo 20 interface một method nhưng không có consumer thật. |
| Subclass chỉ muốn dùng lại vài helper/thuật toán của cha. | **Replace Inheritance with Delegation/Composition**. | Tái sử dụng implementation mà không thừa hưởng lời hứa API. | Chuyển mọi logic vào một service locator khó test. |
| Một module giả kế thừa để dùng helper nội bộ. | **Extract Function / Utility / Policy** đúng trách nhiệm. | Không tạo quan hệ is-a giả. | Utility trở thành God Module và lộ internals. |
| Hành vi phụ thuộc trạng thái/chính sách thật. | **State pattern / Domain operation / Policy**. | Thể hiện điều kiện cho phép thao tác rõ. | Dùng subtype để biểu diễn trạng thái thay đổi liên tục. |
| Concrete class của SDK không thể sửa. | **Adapter** sang port/capability. | Che API ngoài và chuẩn hóa lỗi. | Adapter tuyên bố năng lực SDK không hỗ trợ. |
| Lớp cha có method default **throw NotSupported**. | **Extract optional capability**, đôi khi biến thành abstract ở nơi bắt buộc. | Không còn default từ chối khiến caller tưởng hỗ trợ. | Ép subclass implement stub throw chỉ để compile. |
| Subclass override method cha để no-op có chủ đích. | **Xem lại contract** hoặc Null Object đúng ngữ nghĩa. | Phân biệt no-op hợp lệ với thành công giả. | Nuốt lỗi hoặc làm mất audit/payment/delete. |
| Hai class có hành vi, invariant và trách nhiệm hoàn toàn giống nhau. | **Giữ kế thừa có kiểm chứng**, hoặc composition nếu linh hoạt hơn. | Kế thừa vẫn có thể hợp lý. | Thay tất cả bằng interface chỉ vì khẩu hiệu. |

### 9.1. Composition để tái sử dụng mà không thừa hưởng capability

Giả sử archive và kho có thể sửa đều cần chuẩn hóa ID. Từng có ý định cho archive **extends WritableStore** chỉ để dùng helper:

~~~typescript
class DocumentIdRules {
  normalize(raw: string): string {
    return raw.trim();
  }
}

class ArchiveQueryService {
  constructor(
    private readonly reader: DocumentReader,
    private readonly ids: DocumentIdRules
  ) {}

  async load(rawId: string): Promise<DocumentSnapshot | null> {
    return this.reader.get(this.ids.normalize(rawId));
  }
}
~~~

Đây là **một ví dụ nhỏ về composition**. **DocumentIdRules** chỉ giữ quy tắc được chia sẻ thực sự; ArchiveQueryService không cần thừa kế phương thức put/remove. Nếu **normalize** chỉ là một dòng được dùng một nơi, có thể dùng hàm thuần thay vì tạo class mới.

### 9.2. Vì sao không chỉ đổi tên **ReadOnlyDocumentStore**?

Tên “ReadOnly” giúp người đọc nhận ra hạn chế, nhưng khi object vẫn được truyền dưới kiểu **DocumentStoreBefore**, consumer của lớp cha vẫn có thể gọi **put/remove**. **Tên lớp không sửa được hợp đồng.**

### 9.3. Vì sao không thêm **isReadOnly()** vào mọi store?

~~~typescript
if (!store.isReadOnly()) {
  await store.remove(id);
}
~~~

Cách này có thể hợp lệ nếu hệ thống cần **capability negotiation động** (quyền thay đổi theo kết nối, plugin runtime) và contract mô tả điều gì xảy ra khi không hỗ trợ. Nhưng nếu archive **luôn chỉ đọc**, đưa đối tượng ấy vào một kiểu hứa full write rồi yêu cầu mọi caller kiểm tra flag có thể làm phức tạp hóa API.

Ngoài ra, giữa **isReadOnly()** và **remove()**, quyền truy cập thực có thể thay đổi. **Check-then-act** không thay thế authorization/transaction ở thời điểm thực thi.

### 9.4. Vì sao **try/catch Unsupported** không phải thiết kế mặc định?

Nếu **saveDocument** thực sự yêu cầu ghi, bắt rồi bỏ qua Unsupported khiến bước tiếp theo tin rằng đã lưu. Cần báo lỗi đúng hoặc **đảm bảo writer có capability** ngay từ dependency. Chỉ dùng **try/catch** để điều khiển fallback khi đó là một **chính sách được xác nhận**, với hậu điều kiện riêng, test riêng và không đánh đồng “không lưu” với “lưu thành công”.

## 10. Phân biệt các kiểu “vô hiệu hóa” theo hậu quả

Khi review một subclass, không chỉ tìm **throw new Error("Not supported")**. Cùng ý tưởng “tránh làm việc của cha” có nhiều hình thức:

### 10.1. Ném lỗi cho mọi lời gọi

~~~typescript
override put(_document: DocumentSnapshot): Promise<void> {
  return Promise.reject(new Error("Archive is read-only"));
}
~~~

Ưu điểm duy nhất so với no-op là **caller có thể nhìn thấy sự từ chối**. Nhưng nếu caller có quyền dùng **DocumentStore** và kỳ vọng mọi implementation đều ghi được trong điều kiện hợp lệ, lỗi này vẫn cho thấy contract bị khai báo quá rộng.

**Đừng chữa bằng catch tất cả** rồi tiếp tục như đã lưu. Tốt hơn là không cấp một dependency chỉ đọc cho use case cần writer.

### 10.2. Hoàn tất thành công mà không thực hiện hành động

~~~typescript
override remove(_id: string): Promise<void> {
  return Promise.resolve();
}
~~~

Với **remove** hứa tài liệu vắng mặt sau thành công, đây là **false success**. Nó có thể làm lệch UI, audit hoặc các hành động tiếp theo. Nếu đây là xóa dữ liệu cá nhân theo yêu cầu pháp lý, hậu quả còn nghiêm trọng hơn.

Để phát hiện, cần **test hậu điều kiện và side effect**, không chỉ test method không throw.

### 10.3. Trả giá trị mặc định để che thiếu hỗ trợ

~~~typescript
override listVersions(_id: string): readonly number[] {
  return []; // Không hỗ trợ history nhưng giả vờ "không có version".
}
~~~

Nếu **[]** theo contract nghĩa là **đã kiểm tra và không có version**, việc dùng nó để biểu diễn **chưa từng thực hiện truy vấn** làm mất thông tin. Cần tách capability **VersionHistoryReader**, hoặc công bố rõ trạng thái không hỗ trợ nếu contract yêu cầu negotiation.

### 10.4. Trả null/false như một nhãn lỗi mơ hồ

~~~typescript
override canDelete(_id: string): boolean {
  return false;
}
~~~

Hàm **canDelete** có thể hợp lệ nếu nó đúng nghĩa truy vấn **“hiện tại có được phép xóa không?”**, và với archive đáp án thật sự là false. Nhưng nếu một subclass trả false để **khỏi triển khai luật quyền và trạng thái** mà cha hứa, cần điều tra.

Đặc biệt không dùng cùng giá trị **false** cho ba trạng thái **không có quyền**, **tài liệu đã xóa** và **capability không tồn tại** nếu use case cần phân biệt.

### 10.5. Hủy tác dụng của method cha

~~~typescript
class MockedStoreWithRollback extends MutableDocumentStoreBefore {
  override async put(doc: DocumentSnapshot): Promise<void> {
    await super.put(doc);
    await super.remove(doc.id); // Cố ý xóa ngay sau khi ghi.
  }
}
~~~

Method này vẫn gọi **super.put** nhưng hậu điều kiện **put thành công → get trả tài liệu** bị phá. Override không nhất thiết mang tên **NotSupported** mới là vi phạm.

### 10.6. Dùng điều kiện “đặc biệt” để tránh làm việc

~~~typescript
override async put(doc: DocumentSnapshot): Promise<void> {
  if (this.archiveMode) return;
  await super.put(doc);
}
~~~

Nếu **archiveMode** là một capability cố định, class đang quảng cáo khả năng ghi nhưng có một chế độ báo thành công giả. Nếu flag thực sự đại diện trạng thái bảo mật tạm thời, method phải phản ánh chính sách lỗi đã công bố và không được ngầm biến **đã lưu** thành **không lưu**.

## 11. Khi base class có method mặc định **throw**

Một biến thể phổ biến không nằm trong subclass mà ở **thiết kế của lớp cha**:

~~~typescript
abstract class FileExporterBase {
  abstract export(): string;

  preview(): string {
    throw new Error("Preview is not supported");
  }

  upload(): Promise<void> {
    return Promise.reject(new Error("Upload is not supported"));
  }
}
~~~

Tất cả subclass nhận thêm **preview/upload** dù không có nghĩa vụ thực tế hay không hỗ trợ. Nếu consumer được khuyến khích coi mọi **FileExporterBase** đều preview/upload được, thiết kế rất dễ tạo **Refused Bequest**.

### 11.1. Có nên biến method thành **abstract**?

Nếu **mọi implementation thuộc kiểu này bắt buộc phải thực hiện preview**, một method **abstract preview()** có thể làm nghĩa vụ rõ hơn. Compiler sẽ buộc lớp con cung cấp chữ ký.

Nhưng nếu CSV **về bản chất không có preview** hoặc upload thuộc lớp khác, ép subclass viết **preview() { throw ... }** chỉ chuyển vị trí lỗi. Cần thay ranh giới:

~~~typescript
interface FileExporter {
  export(): string;
}

interface PreviewableExporter {
  preview(): string;
}

interface UploadableExporter {
  upload(): Promise<void>;
}
~~~

Các interface trên là ví dụ về **Interface Segregation**; không nhất thiết mọi dự án cần tách từng khả năng thành một interface một method. Chỉ phân chia tại nơi có nhu cầu consumer hoặc implementation khác nhau có thật.

### 11.2. Hook tùy chọn có **default no-op** có thể đúng

~~~typescript
abstract class Job {
  abstract execute(): Promise<void>;

  protected onProgress(_percent: number): void {
    // Theo contract: hook quan sát tiến độ là tùy chọn.
  }
}
~~~

Nếu **onProgress** rõ ràng là hook tùy chọn không yêu cầu side effect, no-op là một implementation hợp lệ. Không nên áp câu “method rỗng luôn là smell”.

Khác biệt với **remove** ở ví dụ chính là **hậu điều kiện**: Job không hứa hook tạo event bắt buộc, còn DocumentRemover hứa xóa khi thành công.

### 11.3. Những phương thức “thừa kế để tái sử dụng code” cũng đáng xem

Nếu archive **extends** mutable storage chỉ vì cần **normalizeId** và một logger, nó đang nhận thừa các method ghi/xóa không mong muốn. Có thể đưa **normalizeId** thành hàm thuần, value object hoặc helper được composition, để mối quan hệ **“có sử dụng chức năng”** không bị diễn đạt sai thành **“là một loại có cùng capability”**.

## 12. Hai ví dụ phản chứng: cùng throw nhưng thiết kế khác nhau

### 12.1. Một player không có khả năng tua

~~~typescript
abstract class MediaPlayer {
  abstract play(): Promise<void>;
  abstract pause(): Promise<void>;
  abstract seekTo(seconds: number): Promise<void>;
}

class LiveAudioPlayer extends MediaPlayer {
  async play(): Promise<void> { /* bắt đầu stream */ }
  async pause(): Promise<void> { /* tạm dừng stream */ }

  async seekTo(_seconds: number): Promise<void> {
    throw new Error("Live stream cannot seek");
  }
}
~~~

**Giả định cho ví dụ:** stream này **không có khả năng tua**, kể cả DVR. Nếu **MediaPlayer** hứa mọi player đều tua được đến một thời điểm hợp lệ, lớp LiveAudioPlayer không thể thay thế về capability **seek**.

Có thể tách:

~~~typescript
interface Playable {
  play(): Promise<void>;
  pause(): Promise<void>;
}

interface Seekable {
  seekTo(seconds: number): Promise<void>;
}
~~~

Player video theo yêu cầu có thể cung cấp **Playable & Seekable**, còn live stream chỉ cung cấp **Playable**. Không nên thêm **seekTo** giả rồi yêu cầu UI bắt lỗi Unsupported, nếu live stream vốn không thể tua và UI biết capability ngay từ contract.

**Ngoại lệ cần nhớ:** có live stream hỗ trợ time-shift/DVR. Không suy từ chữ “live” rằng mọi live player không tua được; phải xác nhận sản phẩm và API.

### 12.2. Một tài liệu tạm thời bị khóa

Ngược lại, một tài liệu thuộc kho ghi được có thể **tạm thời không cho put** vì lock, version conflict hoặc quyền user:

~~~typescript
async function updateWhenAllowed(
  writer: DocumentWriter,
  document: DocumentSnapshot
): Promise<void> {
  // Implementation thật kiểm tra quyền, version và lock.
  await writer.put(document);
}
~~~

Nếu contract **DocumentWriter** cho phép **PermissionDenied/Conflict** khi điều kiện lưu không thỏa, một lời gọi **put bị từ chối trong vài trạng thái** là hợp lệ. Không vì thế biến nó thành một **ReadOnlyWriter** subclass luôn throw.

**Phân biệt quan trọng:** **“không được làm bây giờ”** (state/permission) khác **“không có khả năng này theo thiết kế”** (capability).

## 13. Khi cần mô hình capability động

Không phải lúc nào capability cũng cố định tại thời điểm biên dịch:

- Plugin có thể được nạp/tắt ở runtime.
- Người dùng có thể mua license cho một chức năng.
- Một thiết bị có thể kết nối hoặc không.
- Một provider có thể quảng bá capability theo phiên bản.
- Quyền hiện hành có thể đổi trong lúc xử lý.

Trong các trường hợp ấy, **capability negotiation** có thể là một phần API:

~~~typescript
type StoreCapabilities = Readonly<{
  canRead: boolean;
  canWrite: boolean;
  canDelete: boolean;
}>;

interface CapabilityAwareStore {
  capabilities(): StoreCapabilities;
}
~~~

Nhưng một **canWrite** ở thời điểm kiểm tra **không bảo đảm** thao tác tiếp theo thành công. Caller vẫn phải xử lý lỗi quyền, version, network và concurrency ở thời điểm thực thi.

Nếu capability chỉ khác nhau **cố định giữa các implementation nội bộ**, mô hình typed Reader/Writer/Remover ở mục 7 thường diễn đạt năng lực rõ hơn và tránh cho mọi consumer phải tự kiểm tra flag.

### 13.1. Không kết luận mọi **UnsupportedOperation** đều sai

Một framework mở có thể **công bố minh bạch** rằng một phương thức chỉ được phép khi capability được quảng bá, và định nghĩa **Unsupported** là một kết quả chính thức. Nếu mọi caller tuân thủ hợp đồng ấy, không nhất thiết có vi phạm LSP vì **hợp đồng cha vốn không hứa hỗ trợ thao tác vô điều kiện**.

Tuy nhiên, đây có thể vẫn là **giao diện khó sử dụng** nếu đa số caller chỉ cần một khả năng cố định. Nên cân nhắc tách port để giảm nhánh và lỗi runtime.

### 13.2. Không dùng **instanceof** thay cho hợp đồng ở khắp codebase

Nếu một API cần hỗ trợ plugin động, một chỗ kiểm tra **capabilities()** và chọn adapter ở boundary có thể đúng. Nhưng nếu controller, service và job đều phải viết **if (x instanceof ArchiveStore) return**, cấu trúc loại đang lọt ra nhiều nơi.

**Tập trung lựa chọn ở nơi có trách nhiệm**, để use case thông thường nhận đúng capability và không phải biết tên subclass.

## 14. Phân biệt subtype thật với việc dùng kế thừa để tái sử dụng

Kế thừa có thể phục vụ nhiều mục đích:

| Ý định | Có nhất thiết cần **extends**? | Câu hỏi quan trọng |
| --- | --- | --- |
| Định nghĩa một subtype có thể thay thế theo hợp đồng cha. | Có thể hợp lý. | Lớp con có giữ mọi hậu điều kiện và lỗi được phép không? |
| Dùng lại một helper/thuật toán của lớp cha. | Thường có thể dùng composition hoặc hàm thuần. | Có vô tình thừa các capability không hỗ trợ? |
| Thêm tính năng tùy chọn qua override. | Có thể dùng hooks/capability riêng. | Mặc định no-op có được hợp đồng cho phép không? |
| Tùy biến một thuật toán có bất biến chung. | **Template Method** có thể phù hợp. | Các hook có nghĩa và các lớp con giữ invariant không? |
| Thể hiện trạng thái hiện tại của một object. | Không luôn phù hợp. | Trạng thái có đổi runtime khiến subtype khó thay đổi không? |
| Gom các class có tên gần giống vào một cây. | Không đủ cơ sở. | Có lời hứa hành vi chung hay chỉ giống cú pháp? |

### 14.1. “Is-a” phải gắn với năng lực có ý nghĩa

**Archive document source là một document reader**: đúng trong ví dụ.

**Archive document source là một document writer/remover**: sai nếu nó không cung cấp thao tác ấy.

**Kho lưu trữ có thể sửa là một reader, writer và remover**: đúng theo hợp đồng và test ví dụ.

Điều này không phải triết lý rằng tất cả class có state phải chia thành interface. Nó là cách làm cho **lời hứa của kiểu phù hợp với thứ consumer có thể thực sự yêu cầu**.

### 14.2. Composition không tự xóa mọi code smell

Nếu tạo một **DocumentStoreFacade** có method put/remove nhưng bên trong vẫn trả Unsupported/no-op cho archive, ta chỉ chuyển sự bất nhất từ inheritance sang delegation.

**Giải pháp nằm ở hợp đồng năng lực**, không nằm ở việc dùng từ khóa **implements** hay **extends**.

### 14.3. Không tạo lớp con chỉ để thay đổi một cờ trạng thái

Một đơn hàng có thể ở **DRAFT**, **PAID**, **CANCELLED**. Không nhất thiết cần ba subclass được chuyển qua lại chỉ để thay các guard của một entity. Có thể dùng **state + domain operation** hoặc state machine nếu thực tế cần các transitions.

Nếu một subtype có method **confirmPayment** nhưng ở trạng thái CANCELLED luôn throw, phải xem: **đó là một lỗi trạng thái hợp lệ thuộc hợp đồng chuyển trạng thái**, hay do cây kế thừa đang ép đối tượng có năng lực không tồn tại?

## 15. Liên hệ với các code smell khác

| Smell | Mối quan hệ với kế thừa không phù hợp | Điều cần phân biệt |
| --- | --- | --- |
| **Refused Bequest** | Lớp con từ chối một phần interface/hành vi kế thừa. | Một method mặc định no-op hợp đồng hook tùy chọn có thể hợp lệ. |
| **Alternative Classes with Different Interfaces** | Các lớp thật sự cung cấp khả năng khác có thể bị ép chung một interface quá rộng. | Những lớp cùng năng lực nhưng khác tên có thể cần thống nhất, không nhất thiết bỏ inheritance. |
| **Speculative Generality** | Tạo abstract base class cho 10 tính năng tương lai, subclass hiện tại phải throw. | Interface nhỏ phục vụ use case thật có thể hợp lý. |
| **Middle Man** | Thay inheritance bằng nhiều wrapper chỉ forward nhưng vẫn giữ lời hứa giả. | Adapter có contract chuyển đổi thật có giá trị. |
| **Large Class** | Base class quá nhiều trách nhiệm hoặc method tùy chọn. | Một aggregate có nhiều hành vi liên quan invariant có thể hợp lý. |
| **Shotgun Surgery** | Đổi base contract buộc sửa nhiều subclass và mọi caller. | Mở rộng API public có thể cần migration hợp lệ. |
| **Duplicate Code** | Nhiều subclass override cùng method để throw/no-op hoặc cùng xử lý validation. | Cùng lỗi được phát ra đúng hợp đồng không nhất thiết nên gộp. |
| **Repeated Switches** | Caller phải switch subclass trước mỗi thao tác để tránh NotSupported. | Một chỗ capability dispatch tại boundary có thể hợp lý. |
| **Inappropriate Intimacy** | Subclass dựa vào protected/private state phức tạp để đảo tác dụng method cha. | Một protected hook có hợp đồng ổn định không tự sai. |
| **Mutable Data** | Override no-op hoặc rollback khiến state khó suy luận. | Một biến tích lũy private hợp lý không phải smell. |
| **Global Data** | Cấu hình kiểu con trong registry mutable toàn cục để thay capability. | Config process-scoped bất biến có thể là lựa chọn kỹ thuật hợp lý. |

### 15.1. Một hiện tượng có nhiều nguyên nhân

Giả sử có **12 subclass** của **ReportExporterBase**, 8 subclass override **preview** để throw:

- Có **Refused Bequest** vì phần lớn không nhận được method của cha.
- Có thể có **Speculative Generality** nếu preview chưa phải năng lực cần cho các exporter ấy.
- Có thể có **Large Class** ở base nếu nó gom upload, template, preview, email.
- Nếu nhiều caller switch theo tên subclass trước khi preview, có thêm **Repeated Switches**.

Không cần bốn pattern khác nhau cho bốn tên smell. Một thiết kế **capability/port rõ ràng** có thể giải quyết cùng nguyên nhân.

## 16. Chỉ số và bằng chứng khi review

| Chỉ số/bằng chứng | Công dụng | Giới hạn |
| --- | --- | --- |
| **Số override luôn throw** | Khoanh vùng subclass không đáp ứng năng lực cha. | Throw có thể đúng với trạng thái/validation hoặc contract hỗ trợ tùy chọn. |
| **Số override no-op** | Tìm thành công giả hoặc hook không rõ nghĩa. | No-op có thể đúng với idempotent delete/hook tùy chọn. |
| **Số subclass hỗ trợ từng method** | Phát hiện base/interface quá rộng. | Nhiều subtype cùng hỗ trợ một capability chưa bảo đảm semantics giống. |
| **Số caller có instanceof/try-catch Unsupported** | Xem nơi buộc biết concrete type. | Một dispatch point ở boundary có thể hợp lệ. |
| **Sự khác nhau của postcondition** | Tìm vi phạm contract thực sự. | Cần hiểu contract, không suy từ tên method. |
| **Churn khi sửa base method** | Đo phạm vi ảnh hưởng của abstraction. | Một API public thay đổi có thể cần cập nhật nhiều consumer một cách chính đáng. |
| **Contract test failures theo implementation** | Bằng chứng mạnh khi subclass phá behavior. | Test sai contract có thể dẫn đến kết luận sai. |
| **Bug do thành công giả** | Ưu tiên cao ở xóa, thanh toán, quyền và audit. | Không tự chỉ ra refactor tối ưu. |
| **Dependency/import graph** | Cho thấy base kéo nhiều dependency không cần thiết. | Không phát hiện hết plugin/reflection hoặc lỗi semantic. |
| **Số lời gọi compile-time bị từ chối sau phân tách** | Cho thấy capability được diễn đạt rõ hơn. | Structural typing vẫn không chứng minh implementation runtime đúng. |

Không có ngưỡng tự động kiểu **“cứ ba override throw thì phải bỏ inheritance”**. Ưu tiên theo **mức lệch giữa lời hứa và hành vi thực**, cùng hậu quả của nó.

### 16.1. Những trường hợp nên ưu tiên cao

- Một method **confirmPayment/capture** báo thành công nhưng không đổi trạng thái.
- Một method **deletePersonalData** no-op khiến dữ liệu không bị xóa.
- Một method **releaseLock** no-op làm tiến trình khác kẹt hoặc tạo trạng thái sai.
- Một method **auditEvent** no-op nhưng hệ thống tin rằng audit được ghi.
- Một permission check luôn trả **true/false mặc định** để bỏ qua kiểm soát.

Các ví dụ trên có thể là lỗi nghiệp vụ/bảo mật riêng. Việc điều chỉnh inheritance **không thay thế** rà soát phân quyền, transaction hay lưu trữ đáng tin.

## 17. Quy trình refactoring an toàn

### Bước 1 — Xác định một giả thuyết có thể kiểm chứng

Ví dụ: “ArchivedDocumentStoreBefore bị buộc implement put/remove; put luôn throw, remove no-op; vì vậy use case nhận DocumentStoreBefore có thể tưởng đã xóa nhưng tài liệu vẫn tồn tại.”

Đây là giả thuyết cụ thể hơn “cây kế thừa có mùi”.

### Bước 2 — Đọc contract ở cấp người gọi

Ghi **precondition, hậu điều kiện, lỗi, side effect, consistency và permission** của base. Nếu contract thực tế có capability tùy chọn, phải ghi rõ điều kiện negotiation.

### Bước 3 — Kiểm kê implementation và đường kế thừa

Tìm lớp con, các override, method kế thừa không override, protected helpers và các caller dùng type cha. Đặc biệt tìm:

- **throw Unsupported/NotImplemented**;
- method rỗng hoặc trả mặc định;
- **instanceof** và switch theo subclass;
- **try/catch** bỏ qua Unsupported;
- test mock class con chỉ để né method cha;
- plugin/DI/factory trả subclass dưới type cha;
- API public và generated code.

### Bước 4 — Phân loại lý do từ chối

Đánh dấu mỗi method bị từ chối thuộc một trong các trường hợp:

1. **Không có capability theo thiết kế**.
2. **Tạm không được phép** vì trạng thái/quyền/lock.
3. **Lỗi hạ tầng** trong một capability có thật.
4. **Method tùy chọn** theo contract được công bố.
5. **Implementation chưa hoàn thành** cần xử lý như lỗi chất lượng sản phẩm.

Chỉ nhóm 1 thường trực tiếp dẫn đến việc phải **thay ranh giới subtype**. Các nhóm khác cần chính sách riêng, không phải cứ gặp throw thì xóa inheritance.

### Bước 5 — Bảo vệ behavior trước khi sửa

Viết test theo base cho các implementation thật sự đáp ứng base; viết characterization test minh họa subtype không phù hợp; xác định các lỗi bắt buộc và trạng thái sau thành công.

Nếu phát hiện no-op thành công giả, test phải cho thấy hậu điều kiện bị phá. Không biến “xóa thành công giả” thành đặc tả được giữ mãi.

### Bước 6 — Thiết kế capability sát use case

Từ các consumer thực tế, chọn **DocumentReader**, **DocumentWriter**, **DocumentRemover**, hoặc một tổ hợp nhỏ hơn nếu các capability luôn đi cùng nhau. Không tự tạo hệ thống permission/registry phức tạp khi chỉ có hai implementation cố định.

### Bước 7 — Di chuyển implementation

Để mutable store triển khai đúng các capability nó có; archive chỉ triển khai Reader. Nếu chỉ dùng lại vài helper của base, chuyển helper sang composition/function với owner rõ.

### Bước 8 — Di chuyển consumer và kiểm tra lỗi

Use case đọc chỉ nhận Reader; use case ghi chỉ nhận Writer; xóa chỉ nhận Remover. Giữ transaction, authorization và cách báo lỗi theo contract đã xác nhận. Tránh bỏ qua mọi Unsupported chỉ để test xanh.

### Bước 9 — Quản lý API công khai và migration

Nếu **DocumentStoreBefore** là SDK type được publish, không xóa ngay chỉ vì code nội bộ đã chuyển. Có thể giữ một **compatibility adapter**, đánh dấu deprecation, version và ghi kế hoạch di chuyển. Tuy nhiên, **adapter không được tuyên bố tính đúng của một hợp đồng cũ vốn mâu thuẫn**. Phải cô lập nơi dùng legacy và công bố giới hạn khi cần.

### Bước 10 — Kiểm tra lại contract, hiệu năng và luồng dữ liệu

Chạy unit/contract/integration tests đúng phạm vi ở giai đoạn QA của dự án. Xem số caller còn instanceof, lỗi runtime, loại dependency và thời gian/chi phí thay đổi khi có chức năng mới.

Trong nhiệm vụ soạn bài này, các code/test là minh họa kiến thức; **không thực thi test trong workspace** theo phạm vi STEP 4 NEW.

### Bước 11 — Thử một thay đổi giả định

Ví dụ có yêu cầu thêm **snapshot archive streaming** nhưng không thêm quyền ghi. Với API capability, ta có thể bổ sung **StreamReadable** theo nhu cầu thật mà không buộc writer và remover sửa. Nếu chỉ tạo thêm method **stream()** trong một base class toàn năng và nhiều subclass throw, design smell có thể tái xuất hiện.

## 18. Tình huống đối chiếu khi code review

### Tình huống A — Archive luôn throw khi ghi

**Quan sát:** ArchivedStore extends WritableStore; **put()** luôn throw với mọi document hợp lệ.

**Chẩn đoán:** Ứng viên Refused Bequest mạnh. Archive không nên được cung cấp như một writer nếu nó không có capability ghi theo thiết kế. Tách Reader và Writer, rồi test use case nhận dependency đúng.

### Tình huống B — Delete là no-op nhưng được báo thành công

**Quan sát:** ReadOnlyStore.remove(id) trả Promise resolved, tài liệu vẫn có.

**Chẩn đoán:** Nguy hiểm nếu hợp đồng cha hứa dữ liệu sẽ vắng mặt. Test hậu điều kiện và sửa abstraction, không chỉ thêm log “đã bỏ qua”.

### Tình huống C — Xóa ID đã vắng mặt

**Quan sát:** MutableStore.remove("unknown") không đổi Map và không throw.

**Chẩn đoán:** Có thể đúng nếu contract xóa idempotent cho phép trạng thái vắng mặt. No-op ở **một tình huống hợp lệ** khác với no-op cho **mọi lời gọi** vì thiếu capability.

### Tình huống D — Lỗi quyền truy cập

**Quan sát:** DocumentWriter.put trả PermissionDenied khi user chưa được cấp quyền.

**Chẩn đoán:** Nếu base contract hứa chỉ hoạt động với người dùng được cấp quyền, lỗi hợp lệ. Phải giữ authorization ở thời điểm thao tác, không nhất thiết tạo subtype ReadOnlyUserStore.

### Tình huống E — Player live không thể seek

**Quan sát:** LivePlayer extends SeekablePlayer; seekTo luôn throw. Sản phẩm không hỗ trợ time-shift.

**Chẩn đoán:** Nên cân nhắc Playable và Seekable riêng. Nếu sản phẩm có DVR thực, cần xét lại khả năng seek trước khi quyết định.

### Tình huống F — Hook tùy chọn có no-op

**Quan sát:** Một Job base class có **onProgress** mặc định rỗng, subclass không override.

**Chẩn đoán:** Nếu contract đã ghi hook quan sát tùy chọn, no-op hợp lệ. Không chữa bằng cách ép mọi job tạo event giả.

### Tình huống G — Payment gateway giả trả thành công

**Quan sát:** Gateway subclass ghi đè **capture()** thành Promise resolved dù không thu tiền; caller đổi đơn sang PAID.

**Chẩn đoán:** Hậu điều kiện bị phá nghiêm trọng. Nếu cần test double, fake phải có hợp đồng rõ về mô phỏng thành công hoặc trả kết quả từ mô hình trạng thái kiểm chứng được. Không đưa null implementation vào production dưới kiểu hứa đã capture.

### Tình huống H — Base parser hỗ trợ nhiều định dạng

**Quan sát:** AbstractParser có parseJson/parseXml/parseYaml, nhưng JsonParser chỉ dùng parseJson và ném lỗi với hai method còn lại.

**Chẩn đoán:** Có thể thiếu ranh giới năng lực; một interface **parse(input, format)** phù hợp nếu parser có thể chọn format, hoặc **JsonParser.parseJson** riêng nếu nhiệm vụ không hoán đổi. Chọn theo use case và miền input thật, không đổi chỉ vì tên gần giống.

### Tình huống I — 20 subclass đều throw method mới

**Quan sát:** BaseStore thêm **restoreHistory()**, 19 trên 20 subclasses override để throw.

**Chẩn đoán:** Dấu hiệu base quá rộng hoặc tính năng chuyên biệt bị đặt sai nơi. Cân nhắc **HistoryRestorer** riêng; test các implementation thật sự hỗ trợ.

### Tình huống J — Wrapper không giảm lỗi

**Quan sát:** Team thay **ArchiveStore extends WritableStore** bằng **ArchiveStoreAdapter implements WritableStore**, nhưng adapter.put vẫn throw và adapter.remove vẫn no-op.

**Chẩn đoán:** Chỉ đổi kỹ thuật từ inheritance sang composition, **contract vẫn sai**. Phải thay khả năng công bố, không chỉ đổi sơ đồ lớp.

### Tình huống K — Repository nhận object có tính năng tùy chọn

**Quan sát:** Một plugin discovery API công bố **capabilities()** và chỉ cho phép gọi write khi hỗ trợ. Một plugin read-only báo capability chính xác.

**Chẩn đoán:** Không tự vi phạm nếu contract nêu rõ optional capability và caller xử lý Unsupported đúng. Tuy nhiên, với use case cố định cần writer, một port writer riêng có thể rõ và an toàn hơn.

### Tình huống L — Public SDK đang dùng lớp cha cũ

**Quan sát:** DocumentStoreBefore đã export công khai, có consumer ngoài repository.

**Chẩn đoán:** Xóa type hay đổi chữ ký có thể breaking change; cần lộ trình version/deprecation, adapter thích hợp và contract tests. Không khẳng định QA xong chỉ vì tìm kiếm trong repo không thấy usage.

### Tình huống M — Một subclass chỉ đổi validation

**Quan sát:** Base cho phép amount dương, PremiumAccount subclass chỉ chấp nhận amount ít nhất 100.000 dù không có chính sách chung về ngưỡng này.

**Chẩn đoán:** Có thể đã **làm mạnh tiền điều kiện**, khiến caller của base bị bất ngờ. Cần đưa threshold thành rule chung được công bố, policy hoặc interface khác theo domain, không chỉ bắt thêm exception.

### Tình huống N — Một subclass mở rộng không phá nghĩa

**Quan sát:** DatabaseStore subclass thêm caching, logging và compression, nhưng get/put/remove vẫn giữ hợp đồng, kể cả kết quả sau thành công.

**Chẩn đoán:** Override có nhiều code không tự là Refused Bequest. Cần test latency, data integrity và lỗi; không bỏ inheritance chỉ vì subclass có nhiều method override.

## 19. Bài tập tự kiểm tra và gợi ý đáp án

### Bài 1 — Nhận diện dấu hiệu mạnh nhất

**Bài toán:** ReadOnlyStore extends DocumentStore; put luôn throw Unsupported, get hoạt động.

**Hỏi:** Có thể là Refused Bequest không, và cần xác nhận điều gì?

**Gợi ý:** Có khả năng cao nếu DocumentStore hứa put với input hợp lệ. Đọc contract cha trước; nếu ghi là optional capability được công bố, kết luận cần điều chỉnh.

### Bài 2 — No-op nào nguy hiểm?

**Bài toán:** remove(id) của một subclass không sửa state nhưng resolve thành công.

**Hỏi:** Test nào cần có?

**Gợi ý:** Kiểm tra **get(id) trả null sau remove thành công** trong hợp đồng kho có tính nhất quán ngay của ví dụ. Test chỉ resolves.toBeUndefined không bắt được false success.

### Bài 3 — Lỗi trạng thái hợp lệ

**Bài toán:** DocumentWriter.put throw Conflict khi version của document đã cũ.

**Hỏi:** Có phải kế thừa sai?

**Gợi ý:** Chưa chắc; nếu contract cho phép optimistic concurrency conflict, lời gọi bị từ chối có điều kiện là hợp lệ. Không nên gộp với Unsupported cho toàn bộ capability.

### Bài 4 — Thiết kế interface nhỏ

**Bài toán:** Search page chỉ đọc từ archive, editor phải ghi và xóa ở mutable store.

**Hỏi:** Những dependency tương ứng nên là gì?

**Gợi ý:** Search nhận **DocumentReader**; editor nhận **DocumentWriter/DocumentRemover** và có thể Reader nếu cần đọc đối chiếu. Không ép archive nhận ghi/xóa.

### Bài 5 — Có cần tách ba interface?

**Bài toán:** Trong một hệ thống, ghi và xóa luôn đi cùng nhau và chỉ có một use case cần cả hai.

**Hỏi:** Có cần tách mỗi method thành một interface riêng?

**Gợi ý:** Không có quy tắc cố định. Một **DocumentCommands** phù hợp hơn nếu chúng thực sự là một capability được dùng cùng và có cùng owner. Tách theo consumer và hành vi.

### Bài 6 — Null có nghĩa gì?

**Bài toán:** VersionHistoryStore.listVersions() của một subclass luôn trả [] vì chưa làm history.

**Hỏi:** Vì sao có thể sai?

**Gợi ý:** [] có thể nghĩa là **đã tìm nhưng không có version**, không phải **không hỗ trợ history**. Cần capability riêng hoặc một kết quả Unsupported đúng contract.

### Bài 7 — Một hook rỗng

**Bài toán:** Job.onProgress() mặc định rỗng, docs ghi hook là tùy chọn.

**Hỏi:** Có phải no-op vi phạm LSP?

**Gợi ý:** Không nếu hợp đồng không yêu cầu side effect. Cần xét lời hứa, không chỉ body method.

### Bài 8 — Thêm abstract method

**Bài toán:** Team đổi base.preview từ default throw thành abstract preview, các class CSV hiện implement bằng throw.

**Hỏi:** Đã chữa được code smell chưa?

**Gợi ý:** Chưa. Compiler buộc có method nhưng không buộc hỗ trợ hành vi. Nếu preview không thuộc capability CSV, tách Previewable thay vì ép stub.

### Bài 9 — Dùng instanceof ở nhiều nơi

**Bài toán:** Tám services đều kiểm tra store có phải ArchiveStore trước khi delete.

**Hỏi:** Điều đó gợi ý vấn đề gì?

**Gợi ý:** Có thể use case nhận type quá rộng và phải tự tránh một subtype không hỗ trợ. Chọn dependency theo capability hoặc tập trung dispatch tại boundary, không lặp nhánh.

### Bài 10 — Đổi sang composition nhưng vẫn throw

**Bài toán:** ArchivedAdapter implements DocumentWriter rồi put luôn throw.

**Hỏi:** Tại sao vẫn chưa đúng?

**Gợi ý:** Từ khóa extends đã biến mất nhưng adapter vẫn công bố lời hứa sai. Cần adapter chỉ cung cấp Reader, hoặc mô hình capability tùy chọn có contract rõ.

### Bài 11 — Quyền và capability khác nhau

**Bài toán:** MutableStore có put thật, nhưng user A không có quyền ghi.

**Hỏi:** Có nên tạo lớp con ReadOnlyMutableStore cho user A?

**Gợi ý:** Không mặc định. Authorization thường là điều kiện runtime của thao tác, có thể đổi theo request. Xem contract, policy và concurrency; đừng dùng hierarchy để thay chính sách quyền.

### Bài 12 — TypeScript giúp tới đâu?

**Bài toán:** FakeWriter implements DocumentWriter nhưng put trả Promise resolved mà không lưu.

**Hỏi:** Tại sao compiler không báo lỗi?

**Gợi ý:** Structural typing kiểm tra chữ ký, không kiểm chứng hậu điều kiện. Cần contract test và kiểm tra kết quả/side effect thật.

### Bài 13 — Event logger no-op

**Bài toán:** NullLogger.info() no-op, trong khi auditLogger.writeAudit() cần ghi bằng chứng bắt buộc.

**Hỏi:** Có thể gộp chúng vào interface Logger có method audit mặc định rỗng không?

**Gợi ý:** Có rủi ro nếu audit là nghĩa vụ bắt buộc. No-op logging thông thường có thể hợp lệ theo contract; audit có hậu điều kiện mạnh hơn và cần capability/boundary riêng.

### Bài 14 — Hạn chế input ở subclass

**Bài toán:** BaseExporter hứa export mọi báo cáo tối đa 10.000 dòng; RemoteExporter subclass chỉ nhận tối đa 1.000 và luôn throw cho 1.001–10.000.

**Hỏi:** Đây có thể vi phạm gì?

**Gợi ý:** Lớp con làm mạnh tiền điều kiện so với base. Cần contract giới hạn được công bố/capability riêng, hoặc adapter/strategy xử lý theo đúng loại dữ liệu.

### Bài 15 — Thay đổi API public

**Bài toán:** BaseStore đã phát hành cho plugin bên ngoài; nhóm muốn thay bằng Reader/Writer/Remover.

**Hỏi:** Có thể xóa ngay class cũ không?

**Gợi ý:** Không nếu còn cam kết tương thích. Cần versioning, deprecation, migration, contract tests và chỉ gỡ khi consumer được hỗ trợ đã chuyển.

### Bài 16 — Tình huống thanh toán nguy hiểm

**Bài toán:** FakePaymentGateway.capture() trong production resolve thành công nhưng không thu tiền, caller đánh dấu đơn PAID.

**Hỏi:** Refactor chỉ đổi type có đủ không?

**Gợi ý:** Không. Cần bảo đảm điểm cam kết theo contract, idempotency/transaction, kiểm soát DI cấu hình, integration tests và xử lý lỗi. Sai subtype chỉ là một phần rủi ro.

### Bài 17 — Khi nào giữ inheritance?

**Bài toán:** InMemoryStore và DatabaseStore đều hỗ trợ đầy đủ get/put/remove, có test chung và lỗi đúng contract.

**Hỏi:** Có nhất thiết phải bỏ extends?

**Gợi ý:** Không. Kế thừa có thể phù hợp nếu có thuật toán/hợp đồng chung ổn định và không tạo coupling không cần thiết; composition cũng là lựa chọn nếu tái sử dụng implementation tốt hơn.

### Bài 18 — Đánh giá theo thay đổi thật

**Bài toán:** Sau tách capability, thêm một nguồn archive mới chỉ cần hiện thực get; delete use case không thay đổi. Nhưng team tạo thêm 15 interface không có consumer.

**Hỏi:** Thành công ở đâu, quá mức ở đâu?

**Gợi ý:** Thành công vì archive không bị ép hỗ trợ ghi/xóa và delete use case chỉ nhận Remover. Quá mức ở abstraction chưa có nhu cầu; đánh giá cùng coupling, test và độ phức tạp mới.

## 20. Mẫu ghi chú chẩn đoán Inappropriate Inheritance

| Mục | Câu hỏi cần ghi trong code review |
| --- | --- |
| **Kiểu cha và lớp con** | Base/interface nào đang hứa năng lực gì? Subclass nào từ chối? |
| **Method đáng nghi** | Override nào throw, no-op, trả mặc định, hủy side effect hoặc gọi super sai nghĩa? |
| **Contract cha** | Precondition, postcondition, invariant, lỗi/side effect cụ thể là gì? |
| **Phạm vi lỗi** | Từ chối với **mọi input hợp lệ** hay chỉ ở trạng thái/quyền không đáp ứng? |
| **Bằng chứng caller** | Ai dùng subclass dưới type cha? Có instanceof/try-catch Unsupported không? |
| **Tác động** | Thành công giả, dữ liệu không lưu/xóa, thanh toán sai, audit mất, lỗi runtime? |
| **Phản chứng** | Hook tùy chọn, idempotent no-op, permission conflict hoặc capability negotiation hợp lệ? |
| **Owner năng lực** | Cần Reader, Writer, Remover, Seekable, Previewable hay policy/state riêng? |
| **Giải pháp nhỏ nhất** | Interface Segregation, composition, delegation, Adapter, state/policy, giữ kế thừa? |
| **Bên dùng/API public** | DI, plugin, generated code, SDK, serialized data hoặc consumer ngoài repo? |
| **Test hiện có** | Test output/state sau thành công, lỗi hợp lệ và contract ở từng implementation? |
| **Migration** | Cần shim/deprecation/semver, chuyển caller nào trước, khi nào bỏ base cũ? |
| **Tiêu chí thành công** | Caller chỉ nhận capability có thật, không còn fake success, test hợp đồng đúng, không thêm tầng vô ích. |

### 20.1. Danh sách kiểm tra trước khi duyệt PR

- [ ] Đã xác nhận **phương thức của cha thực sự hứa điều gì**, không chỉ nhìn chữ ký?
- [ ] Đã tách **Unsupported toàn cục** khỏi lỗi quyền/trạng thái/hạ tầng có điều kiện?
- [ ] Đã kiểm tra **no-op/sentinel** có phải hậu điều kiện được phép hay không?
- [ ] Consumer chỉ phụ thuộc **capability nó cần**, không phải một all-in-one type giả?
- [ ] Không có adapter mới vẫn **implements** một capability rồi luôn throw/no-op?
- [ ] Test có kiểm tra **state/side effect sau thành công**, không chỉ không throw?
- [ ] Dữ liệu input/output và aliases được bảo vệ đúng hợp đồng?
- [ ] Không có public API/plugin/ORM bị phá ngoài kế hoạch migration?
- [ ] Có điều kiện xử lý retry, concurrency và authorization khi thao tác thực sự ghi/xóa?
- [ ] Refactor có giải quyết nguyên nhân mà không tạo God Object, registry hoặc hàng chục interface không cần?

## Ghi nhớ

- **Inappropriate Inheritance** thường bộc lộ khi **subclass phải từ chối một phần hợp đồng cha** bằng **throw Unsupported**, **no-op** hoặc **trả kết quả giả**.
- **Không đánh giá chỉ từ chữ throw**: lỗi trạng thái, validation, quyền và hạ tầng có thể là một phần hợp đồng hợp lệ. Cần xem lời hứa và phạm vi lời gọi hợp lệ.
- **No-op có thể nguy hiểm hơn exception** nếu caller tin thao tác đã thành công. Kiểm tra hậu điều kiện bằng state/side effect, không chỉ kiểm tra method resolve.
- **LSP nói về khả năng thay thế theo hành vi**, không chỉ chữ ký. TypeScript **extends/implements/override** không tự chứng minh class làm đúng việc.
- **Tách capability theo consumer thật sự**: kho archive chỉ cần Reader, kho mutable có thể cung cấp Reader/Writer/Remover. Không ép các lớp phải có method mà chúng không làm được.
- **Composition/Adapter không tự chữa lời hứa sai**. Một adapter vẫn throw/no-op cho phương thức nó tuyên bố hỗ trợ chỉ là đổi hình thức của cùng vấn đề.
- **Không tạo inheritance chỉ để tái sử dụng helper**; cân nhắc hàm thuần, delegation hoặc composition khi quan hệ is-a không phù hợp.
- **Không biến mọi trạng thái thành subtype**: read-only cố định là khác biệt capability; locked/permission conflict có thể thuộc policy runtime.
- **Refactor có bằng chứng và test**: kiểm kê bên gọi, contract, error/side effect, public API và mức ảnh hưởng của thay đổi thật; tránh sửa máy móc theo số override.

Khi thấy một lớp con ghi đè phương thức chỉ để **ném lỗi hoặc không làm gì**, hãy hỏi ba câu: **“Lớp cha đã hứa gì khi method thành công?”, “Lớp con không thể hỗ trợ năng lực ấy hay chỉ gặp một điều kiện lỗi hợp lệ?”, “Use case có thể yêu cầu chính xác capability cần thiết thay vì nhận một kiểu cha quá rộng không?”**. Trả lời bằng hợp đồng, test và quyền sở hữu là cách phát hiện Refused Bequest mà không phá những trường hợp kế thừa đang vận hành đúng.
