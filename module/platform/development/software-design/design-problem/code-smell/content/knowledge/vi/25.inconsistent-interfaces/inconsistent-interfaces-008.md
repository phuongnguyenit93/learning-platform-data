# Tránh ép các lớp khác bản chất vào cùng một hợp đồng

Một nhóm phát triển tạo `RecordStore<T>` với ba phương thức `get()`, `save()` và `delete()` để “thống nhất tất cả lớp lưu trữ”. Repository hồ sơ người dùng hỗ trợ cập nhật và đóng hồ sơ. Nhưng nhật ký kiểm toán (*audit log*) chỉ cho phép **ghi bổ sung**, không được ghi đè hoặc xóa tùy ý. Để thỏa interface, lập trình viên triển khai `AuditStore.delete()` bằng cách ném `NotSupported`, còn `save()` thật ra tạo một sự kiện mới, không phải cập nhật bản ghi. Code biên dịch, nhưng caller nào nhận `RecordStore<T>` cũng có thể gọi những thao tác mà một implementation không thể thực hiện đúng nghĩa.

Đây là một kiểu **Inconsistent Interfaces** (*giao diện thiếu thống nhất*) nguy hiểm: sự không thống nhất không nằm ở tên method mà ở **lời hứa của hợp đồng**. Hai lớp có thể cùng thao tác với dữ liệu nhưng khác về bất biến, vòng đời, quyền ghi, cách xử lý lỗi và ý nghĩa của “thành công”. Ép chúng vào một interface rộng không khiến các khác biệt ấy biến mất; nó chỉ đẩy chúng sang exception, cờ tùy chọn hoặc hành vi giả.

Trong bài **“Tránh ép các lớp khác bản chất vào cùng một hợp đồng”**, ta sẽ học cách giữ **phần tương đồng thực sự**, tách **những khả năng khác bản chất**, và tránh biến thiết kế hướng đối tượng thành một hệ thống abstraction không trung thực. Bài thuộc chương **Giao diện thiếu thống nhất** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**: học nhận diện Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery và những rủi ro về trách nhiệm/khả năng bảo trì; kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi refactor có lý do thay vì máy móc.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **giống cách gọi** với **tương đương về hành vi, bất biến và hậu điều kiện**.
2. Phát hiện interface buộc implementation ném `NotSupported`, trả giá trị giả hoặc hiểu khác cùng một method.
3. Dùng tư duy **Liskov Substitution Principle (LSP)** để kiểm tra liệu caller có thật sự thay thế được implementation hay không.
4. Áp dụng **Interface Segregation Principle (ISP)** và các *capability-specific interfaces* thay vì một hợp đồng “mọi thứ”.
5. Chọn đúng nơi dùng **Adapter**, **domain policy**, **application port**, **composition** hoặc giữ hai interface độc lập.
6. Xây dựng contract test cho hành vi chung và test riêng cho quy tắc khác nhau; chú ý lỗi, concurrency và compatibility.
7. Đưa ra quyết định giữ/tách/gộp có căn cứ dựa trên **semantics, nguồn trách nhiệm và lịch sử thay đổi**, không chỉ sự giống nhau về tên.

## 1. Một interface là lời hứa, không chỉ là danh sách method

Giả sử có giao diện:

~~~typescript
interface RecordStore<T> {
  get(id: string): Promise<T | null>;
  save(record: T): Promise<void>;
  delete(id: string): Promise<void>;
}
~~~

Một người đọc tự nhiên có thể hiểu:

- `get(id)`: trả bản ghi có ID đó, hoặc `null` nếu không tồn tại.
- `save(record)`: tạo mới hoặc **cập nhật bản ghi** theo ID.
- `delete(id)`: xóa bản ghi theo chính sách đã công bố.

Nhưng **TypeScript không tự chứng minh các semantics này**. Một class có thể implement đầy đủ chữ ký, rồi ném exception khi gọi `delete()`, hoặc âm thầm ghi bản sao mới khi caller mong đợi overwrite. Giao diện chỉ đúng khi **các hậu điều kiện mà caller dựa vào đều được implementation đáp ứng**.

### 1.1. Bốn cấp độ nhất quán

| Cấp độ | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Cú pháp** | Tên, tham số, kiểu trả về có phù hợp không? | Cả hai có `save(record): Promise<void>` |
| **Ý nghĩa** | Từ “save” có cùng tác dụng không? | Cập nhật hồ sơ khác với append event |
| **Hợp đồng hành vi** | Tiền điều kiện, hậu điều kiện và lỗi có nhất quán không? | `delete` thành công khác `throw NotSupported` |
| **Vòng đời/nhất quán** | Các thao tác có cùng mô hình version, transaction và quyền không? | Hồ sơ mutable khác audit append-only |

**Chỉ giống cấp độ cú pháp chưa đủ** để thiết kế một interface chung. Đó là lý do refactoring giao diện cần xem nghiệp vụ, không chỉ công cụ rename hoặc bộ sinh class.

### 1.2. Khi interface chung có thể đúng

Hai provider lưu file khác nhau đều có khả năng `readObject(key)` với cùng cam kết: trả **đúng nội dung theo key** hoặc trạng thái không tìm thấy, cùng chính sách quyền đã được xác định. Một port **chỉ đọc** có thể là abstraction chung hợp lý dù implementation khác hẳn (local disk, object storage, in-memory fake).

Khi ấy caller chỉ cần hợp đồng đọc, còn adapter có thể che cách truy cập. Điều kiện quan trọng là **mọi implementation được chọn có thể giữ đúng lời hứa**. Một cache có thể trả dữ liệu stale nhưng caller cần dữ liệu mới nhất thì không tự động thay thế được repository authoritative, dù cả hai có `get()`.

## 2. Khác bản chất ở đâu? Sáu chiều cần kiểm tra

Khi định gộp hai lớp, hãy xem chúng có giống nhau ở các chiều liên quan đến caller hay không:

| Chiều | Hồ sơ người dùng | Nhật ký kiểm toán | Hệ quả cho giao diện |
| --- | --- | --- | --- |
| **Bản chất dữ liệu** | Trạng thái hiện tại của một thực thể | Chuỗi sự kiện đã xảy ra | Một bản ghi hiện tại khác lịch sử bất biến |
| **Quyền ghi** | Có thể cập nhật theo rule và version | Chỉ bổ sung sự kiện được phép | `update` không là năng lực chung |
| **Quyền xóa** | Có thể đóng/ẩn/xóa theo chính sách | Thường có retention/append-only policy | Không thể bắt cả hai `delete` tùy ý |
| **Định danh** | `profileId` ổn định qua các lần cập nhật | `eventId` riêng cho mỗi sự kiện | “save cùng ID” có nghĩa khác |
| **Đồng thời** | Cần tránh lost update | Cần chống sự kiện trùng và giữ thứ tự/correlation | Có thể cần version khác idempotency key |
| **Lý do thay đổi** | Quy tắc hồ sơ, quyền riêng tư | Quy định audit, truy vết, lưu giữ | Owner và chu kỳ thay đổi khác |

Trong bài, ta dùng **audit log theo chính sách append-only giả định**. Không khẳng định mọi hệ thống audit đều cấm xóa tuyệt đối: retention, quyền riêng tư và yêu cầu pháp lý có thể đòi *tombstone*, redaction hoặc hủy dữ liệu theo một quy trình chuyên biệt. Điều cần giữ là **không coi việc xóa tùy ý như xóa một bản ghi CRUD thông thường**.

### 2.1. “Cùng dữ liệu” chưa đủ để chung trách nhiệm

Cả hai lớp đều lưu object có `id`, nên ta dễ nghĩ cần một `BaseRepository`. Nhưng **nội dung quyết định cách ứng xử**, không phải hình dạng object. Tương tự:

- Đơn hàng đã thanh toán và giỏ hàng nháp có thể có cùng dòng hàng nhưng khác quyền sửa.
- Báo giá tạm tính và hóa đơn lịch sử đều có tổng tiền nhưng khác thời điểm hiệu lực.
- Cache có thể xóa entry để tối ưu, còn sổ cái giao dịch không thể tùy tiện sửa lịch sử.
- `Clock` và `RandomGenerator` đều trả số, nhưng không thể thay thế nhau chỉ bằng tên `next()`.

Hãy đặt câu hỏi: **caller có thể dựa vào cùng một cam kết mà không cần biết loại cụ thể không?**

## 3. Thiết kế trước: một CRUD interface ép mọi implementation làm điều không thể

Ta mô hình hóa hai loại dữ liệu trong ví dụ:

~~~typescript
type Profile = Readonly<{
  id: string;
  displayName: string;
  status: "ACTIVE" | "CLOSED";
  version: number;
}>;

type AuditEvent = Readonly<{
  id: string;
  profileId: string;
  action: "PROFILE_CREATED" | "PROFILE_CLOSED";
  actorId: string;
  occurredAtIso: string;
}>;

interface CrudStore<T extends { id: string }> {
  get(id: string): Promise<T | null>;
  put(record: T): Promise<void>;
  delete(id: string): Promise<void>;
}
~~~

Để dễ thấy sai lầm, bản `CrudStore` này giả định `put` có semantics **upsert** và `delete` là thao tác **xóa được hỗ trợ**. Hai giả định ấy chưa được diễn đạt bằng type, nhưng consumer dùng tên `CrudStore` thường sẽ dựa vào chúng.

### 3.1. Hồ sơ mutable đáp ứng một phần hợp đồng

~~~typescript
class InMemoryProfileStore implements CrudStore<Profile> {
  private readonly items = new Map<string, Profile>();

  async get(id: string): Promise<Profile | null> {
    return this.items.get(id) ?? null;
  }

  async put(record: Profile): Promise<void> {
    this.items.set(record.id, { ...record });
  }

  async delete(id: string): Promise<void> {
    this.items.delete(id);
  }
}
~~~

Đây là **fake phục vụ minh họa**, chưa có optimistic locking, authorization hay retention policy. Nó giữ được cách hiểu upsert/delete nội bộ cho `Profile`; không có nghĩa ta nên dùng trực tiếp nó trong production.

### 3.2. Audit append-only không thể giữ cùng hậu điều kiện

~~~typescript
class UnsafeAuditCrudStore implements CrudStore<AuditEvent> {
  private readonly events = new Map<string, AuditEvent>();

  async get(id: string): Promise<AuditEvent | null> {
    return this.events.get(id) ?? null;
  }

  async put(event: AuditEvent): Promise<void> {
    if (this.events.has(event.id)) {
      // Không thể upsert/ghi đè audit event.
      throw new Error("Audit events are append-only");
    }
    this.events.set(event.id, { ...event });
  }

  async delete(_id: string): Promise<void> {
    // Hoàn thành chữ ký nhưng vi phạm cam kết CRUD.
    throw new Error("Deleting audit events is not supported");
  }
}
~~~

Class vẫn **implement được** `CrudStore<AuditEvent>` theo TypeScript. Song:

1. `put` không được gọi lại trên ID đã tồn tại, trái nghĩa **upsert**.
2. `delete` luôn thất bại, dù interface nói đây là năng lực sẵn có.
3. Các consumer phải biết ngầm **“nếu là AuditStore thì không gọi delete”**.

Đây là biểu hiện của một **abstraction không trung thực**. Không nên “sửa” bằng cách cho `delete()` trả `void` mà không làm gì: caller sẽ tưởng dữ liệu đã bị xóa, dẫn đến kết quả kiểm toán hoặc quyền riêng tư sai.

### 3.3. Khi caller tin vào interface, hành vi hỏng ở đâu?

~~~typescript
async function replaceThenRemove<T extends { id: string }>(
  store: CrudStore<T>,
  original: T,
  replacement: T
): Promise<void> {
  await store.put(original);
  await store.put(replacement);

  const found = await store.get(original.id);
  if (found === null) {
    throw new Error("Replacement was not stored");
  }
  await store.delete(original.id);
}
~~~

Hàm trên không phải use case tốt để áp cho audit; nó mô tả **hành vi một caller CRUD có quyền kỳ vọng**: có thể thay dữ liệu cùng ID rồi xóa. Với `InMemoryProfileStore`, cách dùng này hoạt động theo giả định. Với `UnsafeAuditCrudStore`, nó thất bại ngay ở `put(replacement)` nếu cùng ID.

**Không thể sửa bằng cách thêm `if (store instanceof UnsafeAuditCrudStore)` vào mọi caller.** Khi caller phải hỏi loại thật trước mỗi thao tác, interface chung đã không còn cung cấp khả năng thay thế độc lập.

## 4. LSP: “có thể gán vào cùng type” khác “có thể thay thế”

**Liskov Substitution Principle (LSP)** yêu cầu implementation có thể được dùng ở những nơi hợp đồng trừu tượng được kỳ vọng mà không làm sai những thuộc tính hành vi được cam kết. Trong thực hành, cần xem **tiền điều kiện, hậu điều kiện, invariant và kiểu lỗi**.

### 4.1. Khung kiểm tra hợp đồng

| Thành phần hợp đồng | Câu hỏi khi thay implementation |
| --- | --- |
| **Tiền điều kiện** | Implementation mới có yêu cầu *nhiều hơn* những gì caller đã được hứa không? |
| **Hậu điều kiện** | Sau khi method thành công, kết quả/trạng thái có còn đúng lời hứa không? |
| **Invariant** | Có làm mất quy tắc an toàn mà caller và domain dựa vào không? |
| **Lỗi** | Có thêm lỗi “không hỗ trợ” cho thao tác vốn được interface tuyên bố hỗ trợ không? |
| **Side effect** | “Lưu” có ghi đè, append, gửi event hay tạo resource mới? |
| **Thời điểm** | Kết quả là ngay khi Promise resolve, hay chỉ là yêu cầu đã nhận? |

Trong ví dụ, **tiền điều kiện** của audit `put` hẹp hơn: chỉ chấp nhận ID chưa tồn tại. **Hậu điều kiện** của audit `delete` không thể giữ: không thể xóa thành công theo nghĩa CRUD. Đây là lỗi thiết kế contract, không phải do TypeScript compile chưa chặt.

### 4.2. Dấu hiệu phổ biến khi vi phạm khả năng thay thế

~~~typescript
class ReadOnlyStore<T extends { id: string }>
  implements CrudStore<T> {
  async get(_id: string): Promise<T | null> {
    return null;
  }

  async put(_record: T): Promise<void> {
    throw new Error("NotSupported");
  }

  async delete(_id: string): Promise<void> {
    throw new Error("NotSupported");
  }
}
~~~

Đoạn này biên dịch nhưng **là một phản ví dụ**. Lớp chỉ đọc không nên bị buộc implement interface ghi. Thay vì “mọi thứ đều là Store”, cần xác định các **năng lực thật sự chung**.

### 4.3. Dấu hiệu tinh vi hơn exception

LSP cũng có thể bị phá **mà không throw**:

- `save()` trong một lớp thực hiện cập nhật, trong lớp khác chỉ ghi log mà không lưu dữ liệu.
- `delete()` ở một lớp xóa ngay, ở lớp khác trả thành công nhưng chỉ đánh dấu chờ phê duyệt; caller tưởng đã xóa.
- `get()` ở một lớp luôn trả dữ liệu mới nhất, ở lớp khác trả stale cache mà không nói rõ.
- `reserve()` ở một lớp giữ hàng thật, ở lớp khác chỉ ghi một yêu cầu giữ hàng; checkout vẫn chấp nhận thanh toán.

Chẩn đoán nên tập trung vào **đầu ra và side effect caller có thể quan sát**, không chỉ hình dạng method.

## 5. Thiết kế sau: tách contract theo năng lực và trách nhiệm

Với ví dụ hồ sơ và audit, ta không cần một `CrudStore<T>` universal. Mỗi use case phụ thuộc vào **năng lực nó thật sự cần**.

~~~typescript
interface ProfileRepository {
  findById(profileId: string): Promise<Profile | null>;

  // Ghi trạng thái mới nếu phiên bản hiện hành khớp.
  save(
    profile: Profile,
    expectedVersion: number
  ): Promise<void>;
}

interface AuditEventAppender {
  // Chỉ bổ sung event mới; có chính sách chống trùng eventId.
  append(event: AuditEvent): Promise<void>;
}

interface AuditEventReader {
  // Đọc lịch sử theo profile, không hứa sửa hoặc xóa sự kiện.
  listForProfile(profileId: string): Promise<readonly AuditEvent[]>;
}
~~~

`ProfileRepository` nói rõ ý định **lưu trạng thái hiện tại theo version**. `AuditEventAppender` nói rõ **ghi bổ sung sự kiện**. `AuditEventReader` phục vụ consumer chỉ cần xem lịch sử, không phải được cấp quyền ghi.

Những interface này là **port theo vai trò**, không bắt buộc mỗi method phải có một class riêng:

- Một adapter audit có thể implement cả `AuditEventAppender` và `AuditEventReader`, nếu cùng mô hình/vòng đời phù hợp.
- Use case chỉ ghi sự kiện nên phụ thuộc **Appender**, không cần thấy quyền đọc/xóa.
- Use case báo cáo nên phụ thuộc **Reader**, không nên được inject một port có thể sửa audit history.
- Profile repository có thể có thêm `create`, `markClosed`, `deleteAccordingToPolicy` nếu thực sự cần và có hợp đồng rõ; không ép giống audit.

### 5.1. Vì sao `save(profile, expectedVersion)` có ý nghĩa?

Trong hệ thống nhiều request, hai người có thể đọc cùng `version = 7`. Nếu cả hai sửa và `save()` ghi đè vô điều kiện, một thay đổi sẽ mất. `expectedVersion` biểu thị **optimistic concurrency control**: chỉ cập nhật khi bản ghi vẫn ở version dự kiến, nếu không trả lỗi conflict. TypeScript signature không tự enforce điều đó; **adapter và test phải thực hiện đúng**.

Tuy nhiên, đưa version vào **mọi** interface lưu trữ không phải mục tiêu. Audit append-only thường cần **idempotency và thứ tự sự kiện** hơn là cập nhật cùng record. Đừng biến điểm khác nhau thực chất thành một `version: number` chung chỉ vì muốn code trông thống nhất.

### 5.2. Phân biệt `append` với `upsert`

| Operation | Ý nghĩa | Trùng ID | Sau khi thành công |
| --- | --- | --- | --- |
| `ProfileRepository.save()` | Lưu snapshot mới khi version khớp | ID của profile đã tồn tại là bình thường | Profile mới được lưu, version tiến |
| `AuditEventAppender.append()` | Ghi sự kiện mới, không sửa event cũ | Phải có quy tắc idempotency/duplicate riêng | Lịch sử có thêm event hợp lệ |
| `AuditEventReader.listForProfile()` | Đọc các event có quyền truy cập | Không liên quan đến overwrite | Trả collection theo ordering đã định |

Một số audit store xử lý duplicate event ID bằng “trả thành công nếu payload giống hệt” để hỗ trợ retry; số khác ném duplicate conflict. Cần **chọn và ghi rõ hợp đồng**, không suy từ tên `append`. Đối với các test bên dưới, ta chọn **cùng event ID và cùng payload có thể retry mà không ghi lặp; cùng ID nhưng payload khác bị từ chối**.

## 6. TypeScript: hiện thực các port với invariant rõ

### 6.1. In-memory ProfileRepository có version

~~~typescript
class VersionConflictError extends Error {
  constructor() {
    super("Profile version conflict");
    this.name = "VersionConflictError";
  }
}

class InMemoryProfileRepository implements ProfileRepository {
  private readonly items = new Map<string, Profile>();

  seed(profile: Profile): void {
    this.items.set(profile.id, { ...profile });
  }

  async findById(id: string): Promise<Profile | null> {
    const profile = this.items.get(id);
    return profile ? { ...profile } : null;
  }

  async save(
    profile: Profile,
    expectedVersion: number
  ): Promise<void> {
    const current = this.items.get(profile.id);
    if (
      current === undefined ||
      current.version !== expectedVersion ||
      profile.version !== expectedVersion + 1
    ) {
      throw new VersionConflictError();
    }
    this.items.set(profile.id, { ...profile });
  }
}
~~~

Ở đây `seed()` là **test fixture helper**, không nằm trong `ProfileRepository` public contract. `findById()` trả copy để caller không sửa Map bằng alias; ví dụ `Profile` chỉ có primitive nên shallow copy là đủ. Nếu có mảng/object lồng nhau, phải xét snapshot/immutability sâu hơn.

`save()` ở fake kiểm tra version theo thao tác tuần tự trong một event loop. **Nó không phải giải pháp concurrency cho database nhiều process**; implementation thật phải thực hiện điều kiện update atomically (ví dụ kiểm tra version tại DB) và xác nhận số row bị thay đổi.

### 6.2. In-memory AuditEventAppender theo idempotency key

~~~typescript
class DuplicateAuditEventError extends Error {
  constructor() {
    super("Conflicting event id");
    this.name = "DuplicateAuditEventError";
  }
}

class InMemoryAuditLog
  implements AuditEventAppender, AuditEventReader {
  private readonly events = new Map<string, AuditEvent>();

  async append(event: AuditEvent): Promise<void> {
    const existing = this.events.get(event.id);
    if (existing !== undefined) {
      const same =
        existing.profileId === event.profileId &&
        existing.action === event.action &&
        existing.actorId === event.actorId &&
        existing.occurredAtIso === event.occurredAtIso;
      if (same) return; // Retry cùng event, không ghi trùng.
      throw new DuplicateAuditEventError();
    }
    this.events.set(event.id, { ...event });
  }

  async listForProfile(
    profileId: string
  ): Promise<readonly AuditEvent[]> {
    return Array.from(this.events.values())
      .filter(event => event.profileId === profileId)
      .map(event => ({ ...event }));
  }
}
~~~

Fake này **không có `delete()` hay `upsert()`**: đó là lựa chọn có chủ đích. Nó cũng chưa xử lý retention, quyền đọc, ký/chống sửa bằng chứng hay ordering mạnh trên nhiều writer. `Map` trong một process chỉ là công cụ học test contract.

Hợp đồng `listForProfile()` trong ví dụ trả sự kiện theo **thứ tự chèn trong Map**, không hứa sắp theo timestamp. Nếu use case cần thứ tự thời gian có tính tái lập, contract phải nêu ordering, tie-breaker và cách phân trang; adapter thật phải thực hiện đúng.

### 6.3. Sơ đồ tách theo năng lực

~~~mermaid
flowchart TD
  A["Use case cập nhật hồ sơ"] --> P["ProfileRepository: findById/save"]
  B["Use case ghi audit"] --> W["AuditEventAppender: append"]
  C["Màn hình audit"] --> R["AuditEventReader: listForProfile"]
  P --> DB1["Profile database adapter"]
  W --> DB2["Append-only audit adapter"]
  R --> DB2
~~~

Điểm quan trọng là **use case chỉ thấy operation hợp lệ với mình**. Sơ đồ không cấm dùng cùng database vật lý; nó diễn đạt **ranh giới trách nhiệm và hợp đồng**, không bắt buộc triển khai microservice hoặc thêm DB mới.

## 7. Khi cùng một use case cần cả hai năng lực

Giả sử đóng hồ sơ cần:

1. Kiểm tra người yêu cầu có quyền.
2. Đọc profile, áp invariant.
3. Chuyển trạng thái `ACTIVE → CLOSED`.
4. Ghi một sự kiện audit mô tả việc đóng.

Đó là **một quy trình điều phối**, không phải lý do để gộp `ProfileRepository` và `AuditEventAppender` thành `UniversalStore`. Một application service có thể nhận **hai port có nghĩa riêng**.

~~~typescript
type CloseProfileCommand = Readonly<{
  profileId: string;
  actorId: string;
  eventId: string;
  occurredAtIso: string;
}>;

type CloseProfileResult = "CLOSED" | "ALREADY_CLOSED";

interface ProfileAuthorizer {
  assertCanClose(
    actorId: string,
    profileId: string
  ): Promise<void>;
}

class CloseProfileService {
  constructor(
    private readonly auth: ProfileAuthorizer,
    private readonly profiles: ProfileRepository,
    private readonly audit: AuditEventAppender
  ) {}

  async execute(
    command: CloseProfileCommand
  ): Promise<CloseProfileResult> {
    await this.auth.assertCanClose(
      command.actorId, command.profileId
    );
    const profile = await this.profiles.findById(
      command.profileId
    );
    if (profile === null) throw new Error("Profile not found");
    if (profile.status === "CLOSED") return "ALREADY_CLOSED";

    await this.profiles.save({
      ...profile,
      status: "CLOSED",
      version: profile.version + 1
    }, profile.version);

    await this.audit.append({
      id: command.eventId,
      profileId: command.profileId,
      action: "PROFILE_CLOSED",
      actorId: command.actorId,
      occurredAtIso: command.occurredAtIso
    });
    return "CLOSED";
  }
}
~~~

**Đây là phiên bản minh họa để thấy các port khác nhau**, chưa phải implementation production an toàn. `profiles.save()` có thể thành công nhưng `audit.append()` thất bại; khi retry, profile đã `CLOSED` và code trả `ALREADY_CLOSED` trước khi ghi audit, khiến **sự kiện bắt buộc bị mất**. Không giải quyết bằng cách bọc hai lời gọi trong `try/catch` rồi trả `CLOSED`.

### 7.1. Ranh giới bền vững: transactional outbox hoặc một command port

Nếu profile và outbox cùng một database hỗ trợ transaction, một application port có thể cam kết **đổi trạng thái và lưu ý định phát audit atomically**:

~~~typescript
interface CloseProfileTransaction {
  closeAndQueueAudit(
    command: CloseProfileCommand
  ): Promise<CloseProfileResult>;
}

class CloseProfileUseCase {
  constructor(
    private readonly auth: ProfileAuthorizer,
    private readonly transaction: CloseProfileTransaction
  ) {}

  async execute(
    command: CloseProfileCommand
  ): Promise<CloseProfileResult> {
    await this.auth.assertCanClose(
      command.actorId, command.profileId
    );
    return this.transaction.closeAndQueueAudit(command);
  }
}
~~~

`CloseProfileTransaction` **không phải giao diện chung cho hai lớp dữ liệu khác bản chất**. Đây là **một hợp đồng nghiệp vụ riêng**: lưu profile đã đóng và bản ghi outbox cần được commit cùng nhau; worker đọc outbox và gửi event audit có retry/idempotency. Nếu audit store ở hệ thống khác, một transaction SQL đơn lẻ không thể rollback việc gửi ra ngoài. Phải thiết kế **outbox, reconciliation hoặc workflow bền vững** theo yêu cầu thật.

### 7.2. Không trộn trách nhiệm vì “chúng luôn được gọi cùng nhau”

Hai port có thể thường xuất hiện cùng use case nhưng **vẫn khác trách nhiệm**. Thay schema profile không nên buộc đổi API append audit; thay retention audit không nên làm hỏng khả năng cập nhật profile. Dùng một application operation để điều phối **khác với bắt hai adapter implement chung một CRUD interface**.

## 8. Kiểm thử để chứng minh một interface chung thực sự thay thế được

Test LSP không chỉ hỏi class có implement được interface không, mà hỏi **mọi implementation có giữ cùng hành vi mà caller dựa vào không**.

### 8.1. Test chẩn đoán interface CRUD bị ép

Đây là test cho thiết kế cũ, có chủ đích mô tả kỳ vọng chung và **thất bại với audit implementation**:

~~~typescript
import { expect, it } from "vitest";

async function crudReplacementContract<T extends { id: string }>(
  store: CrudStore<T>,
  first: T,
  changed: T
) {
  await store.put(first);
  await store.put(changed); // Theo contract: overwrite cùng ID.
  expect(await store.get(first.id)).toEqual(changed);
  await store.delete(first.id);
  expect(await store.get(first.id)).toBeNull();
}

it("ProfileStore đáp ứng CRUD contract", async () => {
  const store = new InMemoryProfileStore();
  await crudReplacementContract(
    store,
    { id: "p-1", displayName: "An",
      status: "ACTIVE", version: 1 },
    { id: "p-1", displayName: "An Nguyen",
      status: "ACTIVE", version: 2 }
  );
});

it("AuditStore KHÔNG đáp ứng CRUD contract", async () => {
  const store = new UnsafeAuditCrudStore();
  await crudReplacementContract(
    store,
    { id: "evt-1", profileId: "p-1",
      action: "PROFILE_CREATED", actorId: "admin-1",
      occurredAtIso: "2026-12-01T00:00:00.000Z" },
    { id: "evt-1", profileId: "p-1",
      action: "PROFILE_CLOSED", actorId: "admin-1",
      occurredAtIso: "2026-12-02T00:00:00.000Z" }
  );
});
~~~

Test thứ hai **dự kiến đỏ**, vì `put` lần hai bị từ chối. Điều đó không chứng minh audit store “cài đặt sai” bất biến append-only; nó chứng minh **`CrudStore` là abstraction sai** để chứa cả hai. Không nên sửa audit store để test CRUD xanh bằng cách cho phép ghi đè lịch sử.

### 8.2. Test hợp đồng ProfileRepository với optimistic version

~~~typescript
import { describe, expect, it } from "vitest";

describe("ProfileRepository", () => {
  it("lưu phiên bản kế tiếp", async () => {
    const repo = new InMemoryProfileRepository();
    repo.seed({
      id: "p-1", displayName: "An",
      status: "ACTIVE", version: 7
    });
    const old = await repo.findById("p-1");
    expect(old).not.toBeNull();

    await repo.save({
      id: "p-1", displayName: "An",
      status: "CLOSED", version: 8
    }, 7);

    expect(await repo.findById("p-1")).toEqual({
      id: "p-1", displayName: "An",
      status: "CLOSED", version: 8
    });
  });

  it("từ chối stale write", async () => {
    const repo = new InMemoryProfileRepository();
    repo.seed({
      id: "p-1", displayName: "An",
      status: "ACTIVE", version: 7
    });
    await expect(repo.save({
      id: "p-1", displayName: "Outdated",
      status: "CLOSED", version: 8
    }, 6)).rejects.toThrow(VersionConflictError);
  });
});
~~~

Ở production, adapter DB phải test **atomic compare-and-swap** với hai transaction/worker thật. Fake trong test chỉ kiểm tra ý nghĩa hợp đồng tại mức đơn vị, không chứng minh hệ thống phân tán tránh lost update.

### 8.3. Test hợp đồng AuditEventAppender

~~~typescript
describe("AuditEventAppender", () => {
  const first: AuditEvent = {
    id: "evt-1",
    profileId: "p-1",
    action: "PROFILE_CREATED",
    actorId: "admin-1",
    occurredAtIso: "2026-12-01T00:00:00.000Z"
  };

  it("ghi một event và đọc lại theo profile", async () => {
    const log = new InMemoryAuditLog();
    await log.append(first);
    expect(await log.listForProfile("p-1")).toEqual([first]);
  });

  it("retry cùng eventId/payload không ghi trùng", async () => {
    const log = new InMemoryAuditLog();
    await log.append(first);
    await log.append({ ...first });
    expect(await log.listForProfile("p-1")).toHaveLength(1);
  });

  it("cùng ID nhưng payload khác bị từ chối", async () => {
    const log = new InMemoryAuditLog();
    await log.append(first);
    await expect(log.append({
      ...first, action: "PROFILE_CLOSED"
    })).rejects.toThrow(DuplicateAuditEventError);
    expect(await log.listForProfile("p-1")).toEqual([first]);
  });
});
~~~

Các test được viết cho **hai hợp đồng độc lập**; không đòi AuditAppender `delete()`, cũng không đòi ProfileRepository tự append event. Một test đúng giúp **bảo vệ khác biệt cần giữ**, không bắt mọi implementation phải giống hệt nhau.

### 8.4. Contract test có thể tái dùng khi có nhiều implementation thực sự tương đương

~~~typescript
type ProfileRepoFactory =
  () => Promise<InMemoryProfileRepository>;

function profileRepositoryContract(
  name: string,
  factory: ProfileRepoFactory
) {
  describe(name, () => {
    it("findById trả null nếu không có dữ liệu", async () => {
      const repo = await factory();
      expect(await repo.findById("missing")).toBeNull();
    });

    it("stale version bị từ chối", async () => {
      const repo = await factory();
      repo.seed({
        id: "p-1", displayName: "An",
        status: "ACTIVE", version: 1
      });
      await expect(repo.save({
        id: "p-1", displayName: "An",
        status: "CLOSED", version: 2
      }, 0)).rejects.toThrow(VersionConflictError);
    });
  });
}

profileRepositoryContract("in-memory profile adapter", async () => {
  return new InMemoryProfileRepository();
});
~~~

Đây là **minh họa contract-test factory cho fake**; để dùng lại giữa in-memory và DB adapter, hãy thay factory bằng `Promise<ProfileRepository>` và thiết kế **fixture setup/reset tách biệt** (không đặt `seed()` vào public port). Contract test tái sử dụng được chỉ khi **các implementation thực sự cam kết cùng semantics**. Không tái dùng CRUD test cho audit chỉ vì cùng lưu dữ liệu.

## 9. Đừng lạm dụng kế thừa: “is-a” phải đúng về hành vi

Một cách ép hợp đồng thường gặp là tạo base class:

~~~typescript
abstract class BaseStore<T> {
  abstract save(item: T): Promise<void>;
  abstract delete(id: string): Promise<void>;
}

class AuditStore extends BaseStore<AuditEvent> {
  async save(_event: AuditEvent): Promise<void> {
    // Append theo quy tắc riêng...
  }

  async delete(_id: string): Promise<void> {
    throw new Error("Audit does not support delete");
  }
}
~~~

Đoạn này có cùng nhược điểm như interface rộng, lại thêm quan hệ kế thừa sai. `AuditStore` **không phải** một dạng store hỗ trợ xóa. Việc subclass có thể override method không biến hậu điều kiện thành đúng.

### 9.1. Abstract class có giá trị khi nào?

Một abstract class có thể hợp lý nếu nhiều implementation thực sự chia sẻ **invariant và algorithm skeleton**. Nhưng chỉ trùng vài dòng `save()/delete()` chưa đủ. Kế thừa tạo coupling với base type, lifecycle, protected state và extension behavior. Nếu chỉ dùng chung **một thuật toán thuần**, composition hoặc helper có tên rõ thường đơn giản hơn.

### 9.2. “Interface dùng chung” không có nghĩa “cùng model dữ liệu”

`RecordStore<T>` trông rất tổng quát, nhưng không có contract về semantics của `save`. Một generic type giảm trùng chữ ký, **không tự tạo trừu tượng nghiệp vụ**. Một port cụ thể `ProfileRepository` có thể dễ hiểu và dễ test hơn một generic `Repository<T, Key, Filter, Mode, Strategy>` với nhiều tham số kiểu không diễn đạt chính sách.

## 10. ISP: chia theo điều consumer cần, không theo mọi method hiện có

**Interface Segregation Principle (ISP)** nhấn mạnh rằng client không nên phụ thuộc vào những khả năng nó không cần. Thiết kế `CrudStore<T>` buộc audit consumer có thể thấy `delete()` dù nghiệp vụ cấm nó.

### 10.1. Trước: một interface “mọi thứ”

~~~typescript
interface EverythingRepository<T> {
  findById(id: string): Promise<T | null>;
  list(): Promise<readonly T[]>;
  create(item: T): Promise<void>;
  update(item: T): Promise<void>;
  delete(id: string): Promise<void>;
  append(item: T): Promise<void>;
  archive(id: string): Promise<void>;
}
~~~

Một provider chỉ đọc hoặc một log append-only sẽ phải cài nhiều phương thức `NotSupported`. Điều đó thường dẫn đến caller dùng chuỗi:

~~~typescript
// Phản ví dụ: logic chọn capability lan ra nơi gọi.
if (store.kind === "AUDIT") {
  await store.append(record);
} else {
  await store.update(record);
}
~~~

Nếu các nhánh xuất hiện ở nhiều controller, job và service, việc thêm một loại mới có thể gây **Repeated Conditionals và Shotgun Surgery**. Vấn đề gốc là **một hợp đồng buộc client hiểu những năng lực khác nhau**.

### 10.2. Sau: port theo use case

~~~typescript
interface ProfileLookup {
  findById(id: string): Promise<Profile | null>;
}

interface ProfileWriter {
  save(
    profile: Profile,
    expectedVersion: number
  ): Promise<void>;
}

interface AuditAppender {
  append(event: AuditEvent): Promise<void>;
}
~~~

Đây là cách **tách vai trò theo nhu cầu**. Không bắt buộc mọi nơi phải tách `ProfileLookup` và `ProfileWriter` nếu cả hai tạo một repository có trách nhiệm và lifecycle thống nhất. Nguyên tắc thực chất: **caller chỉ phụ thuộc các thao tác nó cần và có thể kỳ vọng chúng được hỗ trợ đúng nghĩa**.

### 10.3. Optional method không luôn là giải pháp

~~~typescript
interface MaybeStore<T> {
  get?(id: string): Promise<T | null>;
  put?(record: T): Promise<void>;
  delete?(id: string): Promise<void>;
}
~~~

Điều này diễn đạt khả năng bằng `undefined`, nhưng khiến caller phải kiểm tra `if (store.put)`, xử lý hàng loạt trường hợp thiếu method, và có thể đẩy sai lầm nghiệp vụ sang runtime. Optional capability **có thể hợp lệ** khi ứng dụng thật sự hỗ trợ khám phá tính năng động. Nếu use case bắt buộc cần ghi hồ sơ, inject một **ProfileWriter bắt buộc** tốt hơn `MaybeStore`.

## 11. Adapter có thể che khác biệt cú pháp, không thể giả lập khả năng

Một adapter là nơi hợp lý để dịch **tên method, định dạng hoặc đơn vị** khi hai implementation thực sự có **cùng khả năng**.

~~~typescript
interface RawProfileClient {
  fetch_profile(id: string): Promise<{
    profile_id: string;
    display_name: string;
    state: "active" | "closed";
    rev: number;
  } | null>;
}

class RemoteProfileLookup implements ProfileLookup {
  constructor(private readonly raw: RawProfileClient) {}

  async findById(id: string): Promise<Profile | null> {
    const data = await this.raw.fetch_profile(id);
    if (data === null) return null;
    if (
      data.profile_id !== id ||
      !Number.isSafeInteger(data.rev) ||
      data.rev < 0
    ) {
      throw new Error("Invalid profile provider response");
    }
    return {
      id: data.profile_id,
      displayName: data.display_name,
      status: data.state === "active" ? "ACTIVE" : "CLOSED",
      version: data.rev
    };
  }
}
~~~

Adapter này chuyển **field/schema** mà không biến một operation thành operation khác. Trong production, data từ remote phải coi là `unknown` và **validate toàn bộ shape runtime** trước khi dùng; ví dụ trên dùng SDK typed để tập trung vào ý nghĩa chuyển đổi. Nếu vendor thêm một trạng thái khác `DELETED` nhưng adapter mặc định map nó thành `CLOSED`, phải xem lại contract thay vì im lặng.

### 11.1. Một adapter “giả xóa” không hợp lệ

~~~typescript
// Phản ví dụ: không thể dùng để biến audit log thành CRUD.
async function fakeDeleteAudit(_eventId: string): Promise<void> {
  return; // Nói thành công nhưng thực tế không xóa gì.
}
~~~

Đây là **làm sai hậu điều kiện**, không phải Adapter đúng nghĩa. Nếu ứng dụng cần ẩn dữ liệu audit, hãy định nghĩa năng lực/command riêng `redactSensitiveFields`, `applyRetentionPolicy` hoặc workflow được phân quyền theo hợp đồng thực. Không nói nó giống `delete()` chung nếu các hệ quả quan sát được khác.

### 11.2. Anti-corruption Layer có giá trị gì?

Khi hệ thống ngoài dùng từ `record`, `ledger`, `archive` khác domain nội bộ, một lớp chống xâm nhập mô hình (*Anti-corruption Layer*) có thể tách thuật ngữ, trạng thái, version và lỗi. Lớp này có giá trị ngay cả khi code mỏng. Nhưng không được **đổi nghĩa** hoặc che một khả năng chưa có để core tin rằng vendor hoàn toàn tương đương.

## 12. Một interface chung tối thiểu: khi nào có ích?

Không phải lúc nào giải pháp cũng là **hai interface hoàn toàn tách biệt**. Nếu cả audit và profile có một khả năng đọc giống nhau ở một mức trừu tượng hợp lệ, có thể xây một contract **read-only** có ngữ nghĩa rõ.

~~~typescript
interface FindById<T> {
  findById(id: string): Promise<T | null>;
}
~~~

Nhưng cần tự hỏi:

- `id` trong cả hai domain có cùng kiểu và phạm vi phân vùng không?
- `null` có cùng nghĩa “không tồn tại hoặc không có quyền xem” hay khác nhau?
- Một bên có trả dữ liệu stale/đã redacted theo policy khác không?
- Caller thật sự có use case generic chỉ cần `findById` cho cả hai không?

Nếu **không có consumer generic thật**, việc tạo `FindById<T>` chỉ để DRY chữ ký có thể là **Speculative Generality**. Hai interface cụ thể cùng chứa một method giống nhau **không nhất thiết là Duplicate Code đáng sửa**: chúng có thể diễn đạt hai hợp đồng khác nhau.

### 12.1. So sánh một lựa chọn chung hợp lý và không hợp lý

| Đề xuất | Khi có thể hợp lý | Khi không hợp lý |
| --- | --- | --- |
| `Clock.now()` dùng chung | Mọi consumer cần cùng ngữ nghĩa thời gian được inject | Một bên yêu cầu business date, bên khác cần monotonic clock cho timeout |
| `FindById<T>` | Consumer generic chỉ đọc, cùng not-found/consistency contract | ID, quyền và freshness khác nhau |
| `Writable<T>` | Hai provider hỗ trợ đúng cùng semantics ghi | Một là overwrite, một là append-only |
| `Delete<T>` | Cả hai xóa theo cùng policy có thể cam kết | Một bên không được phép xóa tự do |
| `Iterable<T>` | Mọi implementation có iteration semantics tương thích | Một bên snapshot, một bên stream vô hạn |

**Chia sẻ càng nhỏ càng không tự động càng tốt.** Hợp đồng phải **có consumer, tên và cam kết hữu ích**. Không phải mỗi method trùng nhau đều cần generic base interface.

## 13. Polymorphism đúng: lựa chọn thực sự thay thế nhau

Polymorphism hữu ích khi nhiều class cung cấp **cùng một hành vi mà caller không cần biết loại cụ thể**, chẳng hạn hai implementation gửi thông điệp theo cùng định dạng/đảm bảo giao hàng đã được quy định.

~~~typescript
interface TaxCalculator {
  calculateTaxVnd(input: Readonly<{
    taxableAmountVnd: number;
    jurisdiction: string;
  }>): Promise<number>;
}
~~~

Nếu hai implementation (ví dụ local rules và remote policy engine) đều tính theo **cùng phiên bản luật/đặc tả**, có cùng cách làm tròn và error contract, chúng có thể thay thế sau test. Nhưng nếu một implementation trả **ước tính chưa xác nhận** còn cái kia trả **thuế chốt phải nộp**, cùng chữ ký `Promise<number>` là không đủ.

### 13.1. Quy tắc quyết định

~~~text
Có consumer cần một hành vi chung?
|
+-- Không --> Giữ interface theo trách nhiệm cụ thể; đừng gộp vì giống tên.
|
+-- Có --> Các implementation cam kết cùng hậu điều kiện?
             |
             +-- Có --> Interface chung + contract test có thể phù hợp.
             |
             +-- Không --> Khác biệt chỉ ở representation?
                         |
                         +-- Có --> Adapter chuẩn hóa và test mapping.
                         |
                         +-- Không --> Tách capability hoặc outcome/state;
                                     đừng tạo kết quả giả.
~~~

Đây là **khung suy luận**, không thay thế hiểu nghiệp vụ. Có trường hợp phải sửa đặc tả để thống nhất behavior thật; điều đó là **thay đổi nghiệp vụ có phê duyệt**, không phải refactor “đổi interface”.

## 14. Chi phí bảo trì: khi ép abstraction chung gây Shotgun Surgery

Giả sử API `CrudStore<T>` thêm tham số `force` để có thể xóa cache nhưng không xóa audit:

~~~typescript
interface UniversalStore<T> {
  delete(id: string, force?: boolean): Promise<void>;
}
~~~

Giờ mọi repository phải hiểu `force` dù semantics khác nhau; controller phải biết loại store và cờ nào hợp lệ. Một thay đổi của **cache eviction** khiến module **audit** và **profile** cũng phải sửa interface/build/test — một dấu hiệu coupling sai.

Một abstraction tốt làm thay đổi **đúng nơi chịu trách nhiệm**, không bắt mọi lớp bị sửa vì một chức năng chỉ có ở vài lớp.

### 14.1. Chỉ số nào giúp phát hiện?

| Tín hiệu | Có ích để đo gì? | Giới hạn |
| --- | --- | --- |
| Số method `throw NotSupported` | Interface có khả năng không được mọi implementation hỗ trợ | Có thể là explicit feature discovery hợp lệ ở một API động |
| Số `instanceof`/`kind` trước lời gọi | Consumer phải biết loại cụ thể | Pattern matching có thể đúng khi outcome là union |
| Số tham số Boolean/nullable không áp dụng ở nhiều loại | Hợp đồng chứa các trạng thái không hợp lệ | Có thể do thiếu value object/state |
| Số nơi cùng sửa khi thêm capability | Change propagation/Shotgun Surgery | Cần xem các thay đổi có cùng owner không |
| Số lỗi do “giả thành công” | Vi phạm hậu điều kiện | Phải xác minh nguyên nhân |
| Số test phải bỏ qua cho từng implementation | Contract không chung | Cũng có thể là environment setup lỗi |
| Số dependency từ domain vào SDK cụ thể | Adapter boundary bị xuyên thủng | Một codebase nhỏ có thể chọn kiến trúc đơn giản có chủ đích |
| Thời gian để reviewer hiểu `save()` nghĩa gì | Chi phí nhận thức do contract mơ hồ | Khó đo bằng số dòng đơn lẻ |

Không có ngưỡng “hơn hai `NotSupported` là phải tách”, nhưng **một** `NotSupported` ở method cốt lõi cũng đủ để xem lại semantics, nhất là khi caller không được thông báo trước.

### 14.2. Một phép đo thực tế tốt hơn

Lấy một yêu cầu thật, ví dụ “thêm retention audit theo chính sách mới”. Hỏi:

- Có phải sửa `ProfileRepository` hoặc mọi caller chỉ cập nhật profile không?
- Có phải thêm cờ `isAudit` trong `UniversalStore` không?
- Có thể sửa riêng audit adapter, policy và contract test không?
- Có cần migration/schema/public API không?

Nếu một thay đổi riêng của audit liên tục buộc sửa profile, **ranh giới abstraction có thể đang đặt sai**.

## 15. Migration: tách hợp đồng mà không gây gãy API

Trong codebase đang chạy, việc đổi `CrudStore<T>` sang các port nhỏ có thể ảnh hưởng SDK, plugin, DI container, serialization và hệ thống lưu trữ.

### 15.1. Mở rộng trước khi loại bỏ

1. **Khảo sát mọi implementation và consumer hợp lệ** trong phạm vi được phép: ai dùng `put/delete` và mong kết quả gì?
2. **Đặc tả hành vi đang tồn tại**, kể cả những chỗ trả giá trị giả hoặc không hỗ trợ.
3. **Thêm port mới** `ProfileRepository`, `AuditEventAppender`, `AuditEventReader` song song.
4. **Tạo adapter/implementation đúng contract**, unit/contract tests theo vai trò.
5. **Chuyển từng use case** sang port nó cần; không thay toàn bộ một lượt nếu có consumer ngoài.
6. **Giữ compatibility facade tạm** cho API đã công bố nếu có thể làm đúng semantics; nếu V1 vốn lừa dối thì cần chiến lược versioning/khắc phục rõ, không tiếp tục tạo kết quả sai.
7. **Loại bỏ interface cũ** khi consumer đã chuyển và dữ liệu/DI wiring được kiểm chứng.

### 15.2. Lưu ý khác biệt quan sát được

| Thay đổi | Có thể chỉ là refactor nội bộ? | Cần bảo vệ |
| --- | --- | --- |
| Rename private method trong adapter | Thường có | Test build và mapping |
| Chuyển caller nội bộ từ generic CRUD sang port cụ thể | Có thể | Đầu vào/đầu ra, lỗi, transaction |
| Đổi `delete()` từ ném lỗi sang không làm gì | **Không** | Hậu điều kiện sai, không được làm |
| Đổi upsert thành append-only | Thường **thay đổi semantics** | Tính đúng, dữ liệu lịch sử, lỗi |
| Thêm optimistic locking | Có thể đổi nhánh lỗi/concurrency | API contract, retry, user experience |
| Xóa public interface của SDK | Breaking change | Consumer migration, semver |
| Chuyển event append sang outbox | Có thay đổi về thời điểm phát event | Idempotency, eventual consistency, observer contract |

Không thể dùng “đã bỏ code smell” để biện minh cho việc thay đổi **retention, quyền truy cập hay dữ liệu đã lưu** mà chưa có đặc tả và kế hoạch.

## 16. Những bẫy thường gặp khi gộp hoặc tách giao diện

### Bẫy A — Có cùng tên method là cùng hành vi

`save()` có thể nghĩa upsert, append, submit-for-approval hoặc lưu một bản nháp. Cần **ghi hậu điều kiện**, không suy từ tên.

### Bẫy B — Cho `NotSupported` để giữ interface rộng

Nếu consumer dùng `CrudStore` có quyền gọi `delete`, implementation ném lỗi vì “không hỗ trợ” thì abstraction sai. Tách capability; chỉ dùng unsupported state khi đó là **hợp đồng được công khai và consumer có cách xử lý hợp lệ**.

### Bẫy C — Trả thành công giả để test xanh

Một `delete()` không làm gì nhưng `Promise<void>` resolve có thể làm caller hiểu audit đã bị xóa. Đây là **sai semantics**, không phải Adapter.

### Bẫy D — Dùng một base class generic khổng lồ

`BaseRepository<T, Mode, Policy, Flags, Adapter>` có thể khó hiểu hơn hai port đơn giản. Generic type giúp tái sử dụng cú pháp, không chứng minh các miền có cùng invariant.

### Bẫy E — Tách từng method thành interface riêng không có consumer

ISP không yêu cầu `GetByIdPort`, `GetByIdV2Port`, `GetByIdManager` nếu không có nhu cầu thật. Cần ranh giới theo **khả năng và owner**, không tạo thêm Middle Man.

### Bẫy F — Gom policy độc lập vì trùng một con số

Ngưỡng miễn phí giao hàng và ngưỡng duyệt mua sắm có thể cùng 500.000 VND hôm nay nhưng do hai owner điều chỉnh. Dùng chung một policy làm thay đổi lan sai miền.

### Bẫy G — Cho domain biết loại hạ tầng

`if (store instanceof SqlAuditStore)` trong entity khiến domain phụ thuộc implementation. Hãy chọn capability ở composition/application layer và truyền port có nghĩa.

### Bẫy H — Dùng exception để che state machine

Một thao tác “đang chờ phê duyệt” không tương đương “đã hoàn tất”; một thao tác “không hỗ trợ” không tương đương lỗi tạm thời. Dùng **outcome/command riêng** khi caller phải phân biệt.

### Bẫy I — Bỏ qua dữ liệu lịch sử và retention

Thay model audit có thể ảnh hưởng truy xuất, chính sách xóa dữ liệu cá nhân và quy trình tuân thủ. Không suy rằng append-only nghĩa “giữ mọi dữ liệu mãi mãi”, cũng không dùng CRUD delete tùy ý để xử lý quyền riêng tư.

### Bẫy J — Cho rằng TypeScript `implements` đảm bảo LSP

Compiler kiểm tra phần lớn **shape**. LSP cần kiểm chứng **precondition, postcondition, lỗi và side effect** bằng contract/documentation/test.

### Bẫy K — Đổi contract cùng lúc tối ưu database

Thay upsert, thay transaction, tách interface và đổi schema trong một PR khiến khó biết nguồn lỗi. Khi có thể, tách refactor chữ ký khỏi thay đổi semantics/migration.

### Bẫy L — Bỏ qua consumer runtime

TypeScript interface bị xóa có thể không tồn tại ở runtime, nhưng plugin, DI registration, JSON schema và SDK import vẫn có thể phụ thuộc. Cần kiểm tra **đường tạo object và public API**, không chỉ source dùng trực tiếp.

### Bẫy M — Xóa tầng adapter mỏng có giá trị

Một adapter chỉ 10 dòng nhưng map schema vendor hoặc giữ compatibility API có thể đáng giữ. Đừng chữa Inconsistent Interfaces bằng cách đưa chi tiết bên ngoài vào domain.

### Bẫy N — Test hai implementation bằng một test sai

Nếu audit append-only không hỗ trợ overwrite, ép nó chạy cùng CRUD contract test là **phép thử chứng minh abstraction không phù hợp**, không phải yêu cầu phải sửa audit cho xanh. Viết test cho **hợp đồng đúng của từng năng lực**.

## 17. Liên hệ với các code smell khác trong module

| Smell | Liên hệ với giao diện bị ép buộc | Cần xem bằng chứng gì? |
| --- | --- | --- |
| **Duplicate Code** | Hai interface cụ thể có cùng chữ ký một method | Có **cùng tri thức/hậu điều kiện** hay chỉ trùng cú pháp? |
| **Shotgun Surgery** | Đổi audit retention làm sửa nhiều profile adapters | Có lịch sử thay đổi lan qua các module không liên quan không? |
| **Feature Envy** | Caller kiểm tra `store.kind` và tự xử lý internals | Hành vi có đặt sai ở caller hay abstraction sai không? |
| **Long Method** | Một generic service có nhiều `if` theo loại store | Có cần tách use case theo capability không? |
| **Large Class** | `EverythingRepository` có CRUD, append, archive, search, export | Có nhiều lý do thay đổi/owner độc lập không? |
| **Middle Man** | Interface/adapter mới chỉ forward mà không có contract riêng | Nó có bảo vệ ranh giới hoặc compatibility thật không? |
| **Inappropriate Intimacy** | Entity biết audit DB/SQL vì muốn dùng một generic store | Có thể tách port hạ tầng và domain invariant không? |
| **Repeated Conditionals** | Mọi caller switch `kind === "AUDIT"` trước ghi/xóa | Nên chọn port đúng tại composition root không? |
| **Speculative Generality** | Base interface tạo cho “mọi storage tương lai” | Có consumer/implementation thật đòi chung semantics không? |
| **Primitive Obsession** | ID, version, event correlation cùng là `string` | Value object có giúp tránh trộn identity không? |

Một abstraction chung có thể đồng thời tạo nhiều smell nhưng cần **chẩn đoán nguyên nhân**. Ví dụ, chỉ có hai port cụ thể có cùng method `findById` chưa đủ để kết luận Duplicate Code: contract và owner vẫn có thể khác.

## 18. Bài tập ra quyết định: gộp, tách hay dùng Adapter?

Với mỗi tình huống, hãy xác định **(1)** khả năng có thật của từng lớp, **(2)** hậu điều kiện caller kỳ vọng, **(3)** có abstraction chung trung thực không, **(4)** test nào chứng minh.

### Tình huống A — Hồ sơ mutable và audit append-only

`CrudStore<T>` có `put/delete`. Profile cho phép cập nhật; audit chỉ append. Đội triển khai `AuditStore.delete()` bằng `NotSupported`.

**Gợi ý:** Interface chung quá rộng, vi phạm khả năng thay thế. Tách `ProfileRepository` và `AuditEventAppender/Reader`; test riêng version vs idempotency.

### Tình huống B — Hai object store cùng cam kết đọc dữ liệu

Provider S3-like và local filesystem đều hỗ trợ đọc object qua key với cùng contract về not-found và dữ liệu bytes. Consumer chỉ cần `readObject()`.

**Gợi ý:** Port read-only chung **có thể đúng**, adapter map lỗi/transport. Kiểm tra visibility, authorization, freshness và consistency thực tế trước khi coi chúng thay thế được.

### Tình huống C — Một cache stale và nguồn authoritative

Hai lớp đều có `getBalance(accountId)`; cache có thể trễ vài phút, DB trả số dư dùng để chốt thanh toán.

**Gợi ý:** Không thay cache vào contract yêu cầu số dư authoritative. Có thể tạo `BalancePreview` chấp nhận stale và `AuthoritativeBalance` cho giao dịch; test freshness/consistency/expiry.

### Tình huống D — Hai cách xuất dữ liệu

`SnapshotExporter.export()` trả file hoàn chỉnh; `LiveEventStream` gửi sự kiện liên tục và không có điểm kết thúc cố định. Đội ép cả hai `export(): Promise<Blob>`.

**Gợi ý:** Không cùng lifecycle. Tách `SnapshotExporter` và `EventSubscriber`, hoặc outcome/state rõ khi use case thật sự đòi chọn. Không tạo blob rỗng để “hoàn thành” stream.

### Tình huống E — Adapter chỉ đổi ngôn ngữ field

Hai SDK đều trả profile đã lưu, một bên `display_name`, một bên `displayName`, cùng semantics về revision.

**Gợi ý:** Một port core và hai Adapter có thể phù hợp nếu quy tắc null/version/lỗi tương đương. Test runtime mapping và revision.

### Tình huống F — Refundable và non-refundable payment

Hai phương thức thanh toán đều có `charge()`, nhưng một loại không thể refund; interface yêu cầu `refund()` và implementation trả thành công mà không chuyển tiền.

**Gợi ý:** Vi phạm hậu điều kiện nghiêm trọng. Tách **RefundCapability** hoặc chọn quy trình refund theo policy đã xác minh; không được trả “đã hoàn tiền” giả. Test settlement, trạng thái và idempotency theo provider.

### Tình huống G — Giỏ hàng nháp và đơn hàng đã chốt

Cả hai có `lines`. Đội tạo `MutableOrderLike` với `addLine/removeLine` cho cả Order đã thanh toán.

**Gợi ý:** Bản chất vòng đời khác. Không cho Order chốt thực thi chỉnh sửa như cart; phân biệt domain states/types/commands. Test invariant “đơn đã chốt không tự thay dòng hàng”.

### Tình huống H — Interface có nhiều method, nhưng cùng một Unit of Work

Một transaction object có `begin`, `commit`, `rollback`; mọi caller của transaction cần giữ đúng trình tự và resource lifecycle.

**Gợi ý:** Không bắt buộc tách mỗi method thành port. Chúng có thể là một hợp đồng nhất quán có invariant chung; test lifecycle, rollback và scope.

### Tình huống I — Thời gian khác bản chất

`SystemClock.now()` trả wall time; `ElapsedClock.now()` trả số monotonic dùng đo timeout. Đội ép cả hai `now(): number` để dùng chung.

**Gợi ý:** Cùng kiểu số không có nghĩa cùng semantics. Tách `WallClock` và `MonotonicClock` hoặc dùng loại giá trị khác biệt; test thay đổi wall time không làm sai timeout.

### Tình huống J — Public interface đã có plugin

Các plugin bên ngoài implement `StoragePortV1`. Nội bộ muốn tách thành hai port mới và xóa V1 ngay.

**Gợi ý:** Cần migration/versioning, adapter tương thích khi có thể giữ contract trung thực, consumer tests và kế hoạch deprecation. Không tự phá API chỉ để interface gọn hơn.

### Tình huống K — Một interface chung yêu cầu `archive()`

Profile và report hỗ trợ archive với nghĩa “ẩn khỏi UI”; audit log dùng retention theo policy và không có archive tự chọn.

**Gợi ý:** Đừng ép `archive` như năng lực chung. Tên giống nhau nhưng quyền và hậu điều kiện khác. Tách use case/policy, kiểm tra quyền và dữ liệu lịch sử.

### Tình huống L — Hai method gọi cùng database

`CreateProfileService` và `AppendAuditEventService` đều dùng `database.execute()`. Reviewer muốn gộp vì “đều ghi DB”.

**Gợi ý:** Dùng chung kỹ thuật kết nối không đồng nghĩa chung trách nhiệm. Giữ hai port/contract nghiệp vụ; có thể chia sẻ hạ tầng transaction/outbox phù hợp ở adapter.

## 19. Mẫu review và quy trình refactoring

### 19.1. Ghi bằng chứng thay vì chỉ nhận xét về style

~~~text
Đối tượng:
- CrudStore<T> được implement bởi ProfileStore và AuditStore

Quan sát:
- put() của ProfileStore upsert; AuditStore chỉ insert
- delete() của AuditStore luôn NotSupported
- Caller kiểm tra store.kind trước thao tác

Rủi ro:
- Vi phạm hậu điều kiện mà CrudStore gợi ý
- Việc đổi capability audit khiến profile phải sửa theo
- Test generic cho hai loại không thể có cùng expected behavior

Giả thuyết:
- Hai lớp khác về invariant, lifecycle và ownership
- Không có use case generic cần CRUD cho cả hai

Quyết định đề xuất:
- ProfileRepository: findById/save(expectedVersion)
- AuditEventAppender: append(event), idempotency rõ
- AuditEventReader: listForProfile(...)

Kiểm chứng:
- Contract test profile version và concurrent update
- Contract test audit append/retry/conflicting ID
- App service dùng các port theo trách nhiệm
- Nếu cần atomicity với audit: transaction + outbox

Giới hạn:
- Không thay policy retention hoặc privacy một cách ngầm
- Không xóa public SDK V1 khi chưa migration
~~~

### 19.2. Quy trình ra quyết định

1. **Chụp hợp đồng hiện có.** Danh sách method, precondition, hậu điều kiện, lỗi, side effect và visibility.
2. **Lập bảng capability của từng implementation.** Phương thức nào thực sự thực hiện được? Cần thêm điều kiện gì?
3. **Tìm caller generic thật.** Có code nào thực sự dùng hai implementation thay thế nhau mà không hỏi loại không?
4. **Phân loại giống/khác.** Khác syntax có thể map; khác semantics cần port hoặc workflow khác.
5. **Ghi invariant và owner.** Profile update theo version khác audit append theo idempotency/retention.
6. **Viết test hợp đồng.** Dùng fixture của chính sách, không ép một test sai lên mọi loại.
7. **Chọn refactor nhỏ nhất.** Giữ interface nếu chung lời hứa; dùng Adapter nếu khác biểu diễn; tách port nếu khả năng khác.
8. **Chuyển từng consumer có kiểm soát.** Giữ compatibility khi có API/plugin ngoài và khi làm được đúng semantics.
9. **Kiểm tra lỗi và concurrency.** Database, event/outbox, transaction và trạng thái quan sát được của caller.
10. **Đánh giá sau refactor.** Có giảm `NotSupported`, type checks, change propagation và sai hành vi không? Có tạo thêm abstraction vô ích không?

Nếu thiếu thông tin về consumer ngoài hoặc chính sách retention, kết luận đúng có thể là **chưa đủ bằng chứng để xóa interface công khai**; vẫn có thể tạo port mới cho code nội bộ và ghi kế hoạch tiếp tục.

## 20. Checklist cuối bài

- [ ] Các lớp được dự định gộp có **cùng trách nhiệm nghiệp vụ** hay chỉ cùng kiểu dữ liệu/tên method?
- [ ] Tôi đã viết rõ **tiền điều kiện, hậu điều kiện, lỗi và side effect** của mỗi operation chưa?
- [ ] Một caller nhận interface chung có thể **thay implementation mà không cần kiểm tra loại cụ thể** không?
- [ ] Có method nào phải **`throw NotSupported`**, trả `null` hoặc giả thành công để thỏa interface không?
- [ ] Có khác biệt **append, upsert, delete, archive, retention hoặc trạng thái bất biến** cần giữ không?
- [ ] Các implementation có cùng yêu cầu **freshness, transaction, idempotency và version** không?
- [ ] Nếu chỉ khác naming/schema, Adapter có cô lập được **mà không đổi semantics** không?
- [ ] Nếu khác capability thật, có thể dùng **port theo vai trò/use case** thay vì một interface “mọi thứ” không?
- [ ] ISP có đang bị hiểu sai thành “mỗi method phải có một interface” không?
- [ ] Có consumer generic thực sự cần một base interface hoặc abstract class không?
- [ ] LSP đã được kiểm chứng qua **contract test**, không chỉ compile `implements` chưa?
- [ ] Tôi có đang vô tình đưa **loại hạ tầng, ORM, SDK hoặc flag vendor** vào domain không?
- [ ] Khi hai port cần dùng trong một workflow, có giữ **đúng transaction/outbox và failure recovery** không?
- [ ] Việc sửa audit hoặc profile có còn buộc sửa cả hai chỉ vì generic abstraction không?
- [ ] Public API, plugin, DI registration và dữ liệu lịch sử có được giữ tương thích hay migration rõ không?
- [ ] Thiết kế mới có đơn giản hơn theo **trách nhiệm và chi phí thay đổi**, không chỉ số dòng hoặc số interface?

**Điều cần nhớ:** **Một interface chung chỉ đáng có khi các implementation thực sự giữ cùng lời hứa với caller.** Các lớp có thể giống tên method, kiểu dữ liệu hoặc cách dùng database nhưng khác sâu về **invariant, quyền, vòng đời, trạng thái và hậu điều kiện**. Đừng dùng `NotSupported`, `null` mơ hồ hay thành công giả để ép chúng “thống nhất”. Hãy giữ phần chung có ý nghĩa, cô lập khác biệt cú pháp bằng Adapter, và **tách khả năng khác bản chất bằng các hợp đồng cụ thể**. Đó là cách tránh một giao diện gọn trên giấy nhưng gây lỗi và Shotgun Surgery trong thực tế.
