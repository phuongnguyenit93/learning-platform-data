# Thay quan hệ kế thừa không phù hợp bằng kết hợp đối tượng

Một nhóm xây dựng hệ thống lưu trữ tài liệu. Ban đầu, lớp CloudStorage chứa logic gọi nhà cung cấp cloud. Sau đó sản phẩm cần mã hóa dữ liệu, nén file, cache kết quả và ghi audit log. Nhóm lần lượt tạo EncryptedCloudStorage, CompressedCloudStorage, CachedCloudStorage và AuditedCloudStorage bằng kế thừa. Khi một khách hàng cần vừa mã hóa vừa nén, nhóm tạo thêm EncryptedCompressedCloudStorage. Khi cần cache nữa, lại có thêm một lớp. Các lớp con bắt đầu override put/get, gọi super theo những thứ tự khác nhau và phụ thuộc vào protected field của lớp cha.

Vấn đề không phải là kế thừa luôn xấu. Vấn đề là nhóm đang dùng quan hệ “là một loại” để biểu diễn các **khả năng có thể kết hợp độc lập**. Mã hóa, nén, cache và audit là những trách nhiệm có thể lắp ghép. Một cây kế thừa không thể hiện tốt các tổ hợp này và làm thay đổi ở lớp cha ảnh hưởng tới nhiều lớp con.

Bài học thuộc chương **Tình huống và thực hành** của học phần **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Học phần giúp nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery để phát hiện rủi ro về trách nhiệm và khả năng bảo trì; người học kiểm chứng bằng ngữ cảnh, test và chỉ số rồi chọn kỹ thuật refactoring phù hợp thay vì sửa máy móc. Trọng tâm bài này là xác định khi nào kế thừa vi phạm hợp đồng thay thế hoặc làm ghép nối quá chặt, sau đó chuyển sang kết hợp đối tượng (composition) và ủy quyền (delegation) mà vẫn giữ hành vi quan sát được.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt quan hệ subtype thực sự với việc dùng kế thừa chỉ để tái sử dụng code.
2. Kiểm tra khả năng thay thế theo hợp đồng, invariant và hành vi quan sát được.
3. Nhận diện override làm yếu hợp đồng, phụ thuộc vào protected state hoặc kế thừa nhiều hành vi không cần thiết.
4. Phân biệt các chiều biến thiên độc lập với các subtype có ý nghĩa domain.
5. Thiết kế interface theo capability và lắp ghép implementation bằng composition.
6. Dùng delegation, Strategy và Decorator khi chúng phù hợp với nhu cầu.
7. Chuyển một cây kế thừa sang composition theo từng bước có test bảo vệ.
8. Đánh giá trade-off về số object, cấu hình, thứ tự wrapper, lifecycle và khả năng quan sát.
9. Biết khi nào giữ inheritance vì quan hệ subtype ổn định và có hợp đồng rõ.

## 2. Inheritance và composition giải quyết hai bài toán khác nhau

**Inheritance (kế thừa)** mô tả quan hệ subtype: một đối tượng của lớp con có thể được dùng ở nơi cần lớp cha mà vẫn giữ hợp đồng của lớp cha.

**Composition (kết hợp đối tượng)** xây hành vi của một đối tượng bằng cách chứa và phối hợp các đối tượng khác. Thành phần bên trong có thể được thay thế hoặc kết hợp theo nhu cầu.

| Câu hỏi | Inheritance | Composition |
| --- | --- | --- |
| Quan hệ chính | “Là một loại” | “Có một” hoặc “dùng một” |
| Tái sử dụng | Kế thừa implementation và contract | Ủy quyền cho collaborator |
| Mở rộng | Subclass và override | Thay/lắp collaborator hoặc decorator |
| Ghép nhiều khả năng | Dễ tạo nhiều tổ hợp subclass | Có thể ghép các capability độc lập |
| Coupling | Chặt với base class và lifecycle của nó | Chặt với interface/contract của collaborator |
| Runtime variation | Thường qua subtype | Có thể thay collaborator theo cấu hình/runtime |

Composition không tự động tốt hơn. Nó cũng có thể tạo quá nhiều object, interface và cấu hình. Cần chọn dựa trên quan hệ domain và loại thay đổi dự kiến.

## 3. Khi nào kế thừa là quan hệ hợp lý?

Kế thừa phù hợp khi lớp con thật sự là subtype của lớp cha và có thể thay thế lớp cha trong mọi ngữ cảnh được hợp đồng cho phép.

Hãy kiểm tra:

- Lớp con có giữ invariant của lớp cha không?
- Lớp con có thể thực hiện mọi thao tác được lớp cha công bố không?
- Lớp con có yêu cầu điều kiện đầu vào mạnh hơn không?
- Lớp con có trả kết quả hoặc tạo side effect trái với kỳ vọng của caller không?
- Lớp con có phải override nhiều method chỉ để vô hiệu hóa behavior không cần thiết?
- Quan hệ subtype có ổn định trong domain hay chỉ là cách tái sử dụng code hiện tại?

### 3.1. Ví dụ subtype hợp lý

Một interface Shape có thể công bố area() và các hình Circle, Rectangle đều cung cấp diện tích theo contract. Nếu không có setter hoặc invariant mâu thuẫn, hai implementation có thể thay thế nhau trong code cần Shape.

~~~ts
interface Shape {
  area(): number;
}

class Circle implements Shape {
  constructor(private readonly radius: number) {}

  area(): number {
    return Math.PI * this.radius * this.radius;
  }
}

class Rectangle implements Shape {
  constructor(
    private readonly width: number,
    private readonly height: number
  ) {}

  area(): number {
    return this.width * this.height;
  }
}
~~~

Ở đây interface mô tả capability chung, không buộc một hình phải có những thao tác không phù hợp với nó.

### 3.2. Không lấy “dùng chung vài field” làm bằng chứng subtype

Hai class cùng có id, createdAt và name chưa có nghĩa class này là subtype của class kia. Chúng có thể chỉ dùng chung một value object hoặc interface nhỏ. Kế thừa implementation để chia sẻ vài field thường tạo coupling không cần thiết vào lifecycle và behavior của lớp cha.

## 4. Liskov Substitution Principle và hợp đồng thay thế

Liskov Substitution Principle (LSP) nói rằng object của subtype phải có thể thay thế object của base type mà không làm sai các thuộc tính/hành vi mà caller dựa vào.

Một cách thực hành là xem hợp đồng theo ba phần:

1. **Precondition:** điều kiện caller phải thỏa trước khi gọi.
2. **Postcondition:** điều implementation bảo đảm sau khi gọi thành công.
3. **Invariant:** điều luôn đúng về trạng thái của object.

Subtype không nên đòi caller thỏa điều kiện mạnh hơn base type, cũng không nên làm yếu guarantee mà base type đã hứa. Các invariant của base type phải tiếp tục đúng.

### 4.1. Ví dụ: Square kế thừa MutableRectangle

~~~ts
class MutableRectangle {
  constructor(
    protected width: number,
    protected height: number
  ) {}

  setWidth(width: number): void {
    this.width = width;
  }

  setHeight(height: number): void {
    this.height = height;
  }

  area(): number {
    return this.width * this.height;
  }
}

class Square extends MutableRectangle {
  override setWidth(width: number): void {
    this.width = width;
    this.height = width;
  }

  override setHeight(height: number): void {
    this.width = height;
    this.height = height;
  }
}
~~~

Caller dùng contract MutableRectangle:

~~~ts
function resizeForLayout(rectangle: MutableRectangle): void {
  rectangle.setWidth(5);
  rectangle.setHeight(4);
}

const rectangle = new MutableRectangle(1, 1);
resizeForLayout(rectangle);
console.log(rectangle.area()); // 20

const square = new Square(1, 1);
resizeForLayout(square);
console.log(square.area()); // 16
~~~

Square giữ invariant hai cạnh bằng nhau nhưng không giữ postcondition mà caller mong đợi sau hai lệnh setter độc lập. Vấn đề nằm ở contract của MutableRectangle có thể thay đổi width và height độc lập, trong khi Square không thể đáp ứng.

### 4.2. Sửa contract thay vì ép subtype

Nếu caller chỉ cần một hình có diện tích, dùng Shape.area() như ví dụ trước. Nếu caller cần thay đổi kích thước theo hai chiều độc lập, Square không phải subtype phù hợp của contract đó. Không cần ép mọi hình vào cùng một hierarchy mutable.

### 4.3. LSP không có nghĩa mọi method phải giống nhau

Subtype có thể có thuật toán và side effect nội bộ khác nhau. Điều quan trọng là nó giữ guarantee và semantics công khai. Ví dụ một CloudBlobStore và một InMemoryBlobStore có thể dùng implementation khác nhau nhưng cùng tuân thủ contract lưu/đọc dữ liệu.

## 5. Dấu hiệu kế thừa không phù hợp

| Dấu hiệu | Rủi ro có thể có | Câu hỏi xác minh |
| --- | --- | --- |
| Subclass override method để throw hoặc no-op | Không hỗ trợ contract của base | Caller có hợp lý khi gọi method đó trên mọi subtype không? |
| Subclass chỉ kế thừa để dùng vài field/helper | Coupling vào implementation không liên quan | Có thể dùng collaborator hoặc value object không? |
| Override gọi super rồi sửa kết quả | Phụ thuộc thứ tự và chi tiết của base | Base có extension point ổn định không? |
| Subclass cần truy cập nhiều protected field | Base class khó thay đổi an toàn | State đó có nên được encapsulate sau interface? |
| Thêm một capability tạo thêm nhiều subclass kết hợp | Class explosion | Các capability có thể ghép độc lập không? |
| Base constructor có nhiều tham số không liên quan | Subclass phải biết cấu hình của feature khác | Có thể inject collaborator theo capability không? |
| Base class có nhiều hook/flag cho các subtype | Fragile base class | Có nhiều trách nhiệm đang bị gom vào base không? |
| Caller liên tục kiểm tra subtype cụ thể | Polymorphism không che được biến thể | Contract chung có đúng không? |
| Subclass không thể dùng ở mọi nơi nhận base | Vi phạm substitutability | Precondition, postcondition hoặc invariant nào bị phá? |

Một dấu hiệu đơn lẻ chưa đủ kết luận. Ví dụ override có thể là extension point chủ đích. Hãy xem contract, caller và lịch sử thay đổi.

## 6. Tình huống chính: storage hierarchy phình theo capability

Giả sử ứng dụng lưu blob trong cloud. Contract tối thiểu:

~~~ts
interface BlobStore {
  put(key: string, data: Uint8Array): Promise<void>;
  get(key: string): Promise<Uint8Array | null>;
  delete(key: string): Promise<void>;
}
~~~

Nhóm bắt đầu với một base class:

~~~ts
interface CloudClient {
  upload(key: string, data: Uint8Array): Promise<void>;
  download(key: string): Promise<Uint8Array | null>;
  remove(key: string): Promise<void>;
}

abstract class BaseCloudStore implements BlobStore {
  protected constructor(protected readonly client: CloudClient) {}

  put(key: string, data: Uint8Array): Promise<void> {
    return this.client.upload(key, data);
  }

  get(key: string): Promise<Uint8Array | null> {
    return this.client.download(key);
  }

  delete(key: string): Promise<void> {
    return this.client.remove(key);
  }
}
~~~

Sau đó mã hóa bằng kế thừa:

~~~ts
interface CryptoCodec {
  encrypt(data: Uint8Array): Promise<Uint8Array>;
  decrypt(data: Uint8Array): Promise<Uint8Array>;
}

class EncryptedCloudStore extends BaseCloudStore {
  constructor(
    client: CloudClient,
    private readonly crypto: CryptoCodec
  ) {
    super(client);
  }

  override async put(key: string, data: Uint8Array): Promise<void> {
    await super.put(key, await this.crypto.encrypt(data));
  }

  override async get(key: string): Promise<Uint8Array | null> {
    const encrypted = await super.get(key);
    return encrypted === null ? null : this.crypto.decrypt(encrypted);
  }
}
~~~

### 6.1. Vấn đề xuất hiện khi thêm nhiều capability

Sản phẩm tiếp tục cần:

- Compression để giảm dung lượng.
- Cache để giảm số lần gọi cloud.
- Audit để ghi nhận ai đọc/xóa dữ liệu.
- Metrics để đo latency.

Nếu mỗi tính năng là một subclass và có thể kết hợp độc lập, số tổ hợp tăng nhanh. Với bốn capability nhị phân, số cấu hình tiềm năng đã có thể lên tới 2^4 = 16, chưa kể các backend khác nhau.

Nhóm có thể tạo EncryptedCompressedCloudStore, CachedEncryptedCloudStore, AuditedCompressedCloudStore và CachedEncryptedCompressedAuditedCloudStore. Mỗi lớp mới phải chọn thứ tự gọi super, biết lớp cha có mã hóa trước hay sau khi ghi, và override đúng những method liên quan. Một thay đổi ở BaseCloudStore có thể ảnh hưởng tất cả.

### 6.2. Fragile base class

BaseCloudStore có thể bắt đầu thêm protected hooks như beforePut, afterPut, transformInput, transformOutput và flag enableAudit. Subclass phụ thuộc vào thứ tự hook và giả định nội bộ. Khi base đổi thứ tự gọi, subclass có thể vẫn compile nhưng behavior thay đổi.

### 6.3. Tại sao đây là vấn đề trách nhiệm?

Cloud access, encryption, compression, caching và audit có lý do thay đổi khác nhau. Chúng là các capability phối hợp trong một luồng, không nhất thiết là các loại storage khác nhau trong domain. Cần kiểm tra xem caller cần một BlobStore có contract ổn định, còn các capability được lắp bên trong.

## 7. Chuyển từ kế thừa sang composition

Ý tưởng là giữ contract BlobStore và tạo các object cùng implement contract, mỗi object bọc một BlobStore khác rồi ủy quyền.

### 7.1. Adapter cloud là implementation cơ sở

~~~ts
class CloudBlobStore implements BlobStore {
  constructor(private readonly client: CloudClient) {}

  put(key: string, data: Uint8Array): Promise<void> {
    return this.client.upload(key, data);
  }

  get(key: string): Promise<Uint8Array | null> {
    return this.client.download(key);
  }

  delete(key: string): Promise<void> {
    return this.client.remove(key);
  }
}
~~~

CloudBlobStore chỉ chịu trách nhiệm chuyển contract BlobStore sang CloudClient. Nó không cần biết encryption, compression hoặc audit.

### 7.2. EncodedBlobStore kết hợp compression và encryption

Thay vì hai subclass độc lập, có thể biểu diễn encode/decode như một capability:

~~~ts
interface DataCodec {
  encode(plain: Uint8Array): Promise<Uint8Array>;
  decode(stored: Uint8Array): Promise<Uint8Array>;
}

class EncodedBlobStore implements BlobStore {
  constructor(
    private readonly inner: BlobStore,
    private readonly codec: DataCodec
  ) {}

  async put(key: string, data: Uint8Array): Promise<void> {
    await this.inner.put(key, await this.codec.encode(data));
  }

  async get(key: string): Promise<Uint8Array | null> {
    const stored = await this.inner.get(key);
    return stored === null ? null : this.codec.decode(stored);
  }

  delete(key: string): Promise<void> {
    return this.inner.delete(key);
  }
}
~~~

Codec có thể thực hiện compression rồi encryption khi encode, và giải mã rồi decompress theo thứ tự ngược khi decode. Hợp đồng này giúp EncodedBlobStore không cần biết từng thuật toán cụ thể.

### 7.3. CachedBlobStore bọc một store khác

~~~ts
interface BlobCache {
  get(key: string): Promise<Uint8Array | null>;
  set(key: string, value: Uint8Array): Promise<void>;
  delete(key: string): Promise<void>;
}

class CachedBlobStore implements BlobStore {
  constructor(
    private readonly inner: BlobStore,
    private readonly cache: BlobCache
  ) {}

  async put(key: string, data: Uint8Array): Promise<void> {
    await this.inner.put(key, data);
    await this.cache.set(key, data);
  }

  async get(key: string): Promise<Uint8Array | null> {
    const cached = await this.cache.get(key);
    if (cached !== null) return cached;

    const stored = await this.inner.get(key);
    if (stored !== null) await this.cache.set(key, stored);
    return stored;
  }

  async delete(key: string): Promise<void> {
    await this.inner.delete(key);
    await this.cache.delete(key);
  }
}
~~~

Ví dụ trên ưu tiên tính dễ hiểu. Hệ thống thực tế cần xem xét cache invalidation, lỗi khi cache set thất bại, TTL, consistency và việc copy/mutate Uint8Array để tránh caller sửa dữ liệu đã cache.

### 7.4. AuditedBlobStore thêm audit mà không kế thừa

~~~ts
interface AuditSink {
  record(event: {
    action: "put" | "get" | "delete";
    key: string;
  }): Promise<void>;
}

class AuditedBlobStore implements BlobStore {
  constructor(
    private readonly inner: BlobStore,
    private readonly audit: AuditSink
  ) {}

  async put(key: string, data: Uint8Array): Promise<void> {
    await this.inner.put(key, data);
    await this.audit.record({ action: "put", key });
  }

  async get(key: string): Promise<Uint8Array | null> {
    const result = await this.inner.get(key);
    await this.audit.record({ action: "get", key });
    return result;
  }

  async delete(key: string): Promise<void> {
    await this.inner.delete(key);
    await this.audit.record({ action: "delete", key });
  }
}
~~~

Đoạn này giả định audit là yêu cầu sau thao tác storage. Nếu audit bắt buộc phải được ghi nguyên tử với thay đổi dữ liệu, một AuditSink riêng gọi sau khi put không đủ; cần transactional outbox hoặc cơ chế đồng bộ phù hợp. Contract side effect phải nói rõ audit failure có làm thao tác chính thất bại hay không.

## 8. Lắp ghép object tại composition root

Các wrapper có thể được ghép theo cấu hình:

~~~ts
const cloud = new CloudBlobStore(cloudClient);
const cached = new CachedBlobStore(cloud, cache);
const encoded = new EncodedBlobStore(cached, codec);
const store: BlobStore = new AuditedBlobStore(encoded, auditSink);
~~~

Caller chỉ biết BlobStore:

~~~ts
async function saveDocument(
  store: BlobStore,
  key: string,
  content: Uint8Array
): Promise<void> {
  await store.put(key, content);
}
~~~

Composition root là nơi lắp các implementation và cấu hình. Domain/application code không cần tự tạo cloud client, cache hoặc codec. Trong ứng dụng lớn, dependency injection container có thể đảm nhiệm việc này, nhưng cấu hình phải dễ đọc và có test.

### 8.1. Luồng gọi qua các wrapper

~~~mermaid
flowchart LR
    C["Caller"] --> A["AuditedBlobStore"]
    A --> E["EncodedBlobStore"]
    E --> K["CachedBlobStore"]
    K --> S["CloudBlobStore"]
    S --> P["Cloud provider"]
    A -. "audit" .-> L["AuditSink"]
    E -. "encode/decode" .-> X["DataCodec"]
    K -. "cache" .-> M["BlobCache"]
~~~

Mỗi wrapper có một trách nhiệm, tuân theo cùng contract và ủy quyền cho inner object.

## 9. Thứ tự composition có ý nghĩa

Composition không xóa mọi trade-off. Thứ tự wrapper có thể làm thay đổi semantics:

- Cache ở ngoài EncodedBlobStore có thể cache plaintext.
- Cache ở trong EncodedBlobStore có thể cache ciphertext/compressed bytes.
- Audit ở ngoài có thể ghi nhận thao tác logic của caller.
- Audit ở trong có thể ghi nhận thao tác storage thực tế, bao gồm cache miss nhưng không phải cache hit.

### 9.1. Đặt cache ngoài hay trong encryption?

Nếu cache giữ plaintext, việc đọc cache nhanh nhưng dữ liệu nhạy cảm nằm trong memory/cache ở dạng rõ. Nếu cache giữ ciphertext, cache không thấy plaintext nhưng cần đảm bảo codec/key availability khi đọc. Đây là quyết định security và performance, không chỉ là thứ tự class.

### 9.2. Audit logical operation hay physical access?

Nếu yêu cầu audit là “người dùng đã đọc tài liệu”, audit nên bao quanh toàn bộ store để ghi cả cache hit. Nếu yêu cầu là “cloud provider đã được truy cập”, audit nằm gần adapter và chỉ ghi các lần truy cập thực tế.

### 9.3. Ghi rõ composition trong cấu hình

~~~ts
function buildDocumentStore(deps: {
  cloud: CloudClient;
  cache: BlobCache;
  codec: DataCodec;
  audit: AuditSink;
}): BlobStore {
  const cloudStore = new CloudBlobStore(deps.cloud);
  const cacheLayer = new CachedBlobStore(cloudStore, deps.cache);
  const encodingLayer = new EncodedBlobStore(cacheLayer, deps.codec);
  return new AuditedBlobStore(encodingLayer, deps.audit);
}
~~~

Factory cũng là nơi kiểm tra cấu hình bắt buộc và chọn implementation theo môi trường.

## 10. Composition không chỉ là Decorator

Decorator là một cách dùng composition: object bọc một object cùng interface để thêm behavior trước/sau khi ủy quyền. Nhưng composition còn có các dạng khác.

| Dạng composition | Mục đích | Ví dụ |
| --- | --- | --- |
| Delegation | Chuyển trách nhiệm cho collaborator | OrderService gọi RefundPort |
| Strategy | Thay policy/algorithm | TaxPolicy theo quốc gia |
| Decorator | Bổ sung behavior quanh object | AuditedBlobStore, CachedBlobStore |
| Adapter | Chuyển contract giữa hai API | CloudBlobStore chuyển BlobStore sang CloudClient |
| Facade | Cung cấp API gọn cho nhiều collaborator | CheckoutFacade phối hợp quote và inventory |
| Composite | Đối xử nhiều object như một cấu trúc chung | Nhóm rule validation |

Chọn dạng phù hợp với thay đổi cần hỗ trợ. Không cần gọi mọi collaborator là Strategy hoặc Decorator.

## 11. Dùng Strategy khi thuật toán thay đổi độc lập

Nếu nhiều chính sách vận chuyển có cùng contract nhưng thuật toán khác nhau, Strategy giúp chọn policy mà không tạo subtype của toàn bộ OrderService.

~~~ts
type ShippingContext = Readonly<{
  destinationZone: "local" | "remote";
  weightGrams: number;
  subtotalCents: number;
}>;

interface ShippingPolicy {
  quote(context: ShippingContext): number;
}

class StandardShippingPolicy implements ShippingPolicy {
  quote(context: ShippingContext): number {
    return context.destinationZone === "remote" ? 40_000 : 20_000;
  }
}

class FreeShippingForLargeOrders implements ShippingPolicy {
  constructor(private readonly thresholdCents: number) {}

  quote(context: ShippingContext): number {
    if (context.subtotalCents >= this.thresholdCents) return 0;
    return context.destinationZone === "remote" ? 40_000 : 20_000;
  }
}

class ShippingQuoteService {
  constructor(private readonly policy: ShippingPolicy) {}

  quote(context: ShippingContext): number {
    return this.policy.quote(context);
  }
}
~~~

ShippingQuoteService không cần subclass cho từng loại đơn hàng. Policy có thể được chọn theo tenant, vùng hoặc cấu hình ở composition root.

### 11.1. Khi Strategy không cần thiết

Nếu chỉ có một thuật toán ổn định và không có nhu cầu thay thế, một function thuần có thể đơn giản hơn. Không tạo interface và class cho mọi phép tính nhỏ.

## 12. Tách capability thay vì tạo subclass “không làm được”

Một base interface lớn có thể buộc subtype triển khai thao tác mà nó không hỗ trợ. Ví dụ ReadOnlyBlobStore không thể xóa nhưng vẫn implement BlobStore có delete rồi throw.

~~~ts
interface ReadWriteBlobStore {
  put(key: string, data: Uint8Array): Promise<void>;
  get(key: string): Promise<Uint8Array | null>;
  delete(key: string): Promise<void>;
}

class ReadOnlyBlobStore implements ReadWriteBlobStore {
  constructor(private readonly reader: BlobReader) {}

  async put(_key: string, _data: Uint8Array): Promise<void> {
    throw new Error("READ_ONLY");
  }

  get(key: string): Promise<Uint8Array | null> {
    return this.reader.get(key);
  }

  async delete(_key: string): Promise<void> {
    throw new Error("READ_ONLY");
  }
}
~~~

Nếu caller chỉ cần đọc, contract nên là:

~~~ts
interface BlobReader {
  get(key: string): Promise<Uint8Array | null>;
}

interface BlobWriter {
  put(key: string, data: Uint8Array): Promise<void>;
  delete(key: string): Promise<void>;
}

interface BlobStore extends BlobReader, BlobWriter {}
~~~

Read-only implementation chỉ cần BlobReader. Caller cần ghi nhận BlobWriter hoặc BlobStore. Đây là cách tách capability theo nhu cầu thay vì tạo subtype không thể giữ contract.

## 13. Composition và dependency injection

Composition cần một nơi lắp các thành phần. Dependency injection giúp truyền collaborator vào thay vì class tự tạo chúng.

### 13.1. Constructor injection

~~~ts
interface PaymentCapturePort {
  capture(
    paymentId: string,
    amountCents: number,
    idempotencyKey: string
  ): Promise<void>;
}

interface Clock {
  now(): Date;
}

class RefundUseCase {
  constructor(
    private readonly payments: PaymentCapturePort,
    private readonly clock: Clock,
    private readonly audit: AuditSink
  ) {}
}
~~~

Các dependency được nhìn thấy ngay ở constructor. Điều này giúp reviewer hiểu use case cần gì và test có thể thay implementation.

### 13.2. Tránh Service Locator che giấu dependency

~~~ts
declare const GlobalContainer: {
  resolve<T>(token: string): T;
};

class RefundUseCase {
  async execute(paymentId: string): Promise<void> {
    const payments = GlobalContainer.resolve<PaymentCapturePort>("payments");
    await payments.capture(paymentId, 1000, "key");
  }
}
~~~

Service Locator làm dependency ẩn trong method, khó biết object cần gì và khó test isolation. Có thể dùng container ở composition root, nhưng truyền dependency rõ vào object sử dụng chúng.

### 13.3. Không inject quá nhiều collaborator không liên quan

Nếu constructor có mười dependency vì class có nhiều trách nhiệm, composition không giải quyết vấn đề. Cần xem xét tách use case/policy theo owner, thay vì chuyển một class lớn thành class lớn có constructor dài.

## 14. Rủi ro và trade-off của composition

Composition giảm coupling vào base class nhưng có thể thêm cấu hình và object graph. Hãy đánh giá:

| Lợi ích | Chi phí/rủi ro |
| --- | --- |
| Capability ghép độc lập | Thứ tự lắp ghép có thể ảnh hưởng semantics |
| Thay collaborator lúc runtime | Cấu hình và lifecycle phức tạp hơn |
| Unit test có thể dùng fake | Quá nhiều interface có thể làm test nặng |
| Không phụ thuộc protected state | Delegation chain có thể khó trace |
| Mỗi wrapper có trách nhiệm rõ | Lỗi có thể phát sinh ở nhiều tầng |
| Giảm class explosion | Cần quản lý identity/state giữa wrapper |

### 14.1. Delegation chain quá dài

Nếu request đi qua 12 wrapper chỉ để ghi một object, stack trace và latency có thể khó hiểu. Chỉ tạo wrapper cho behavior có ý nghĩa; gom các bước thuần thành một codec hoặc policy nếu phù hợp.

### 14.2. Lifecycle và resource ownership

Nếu collaborator mở connection, timer hoặc background worker, phải xác định ai tạo, ai dispose và wrapper có sở hữu inner object hay chỉ mượn nó. Không để nhiều wrapper cùng đóng một resource hoặc không ai đóng.

### 14.3. Identity và equality

Wrapper có thể làm thay đổi identity của object. Nếu caller so sánh object bằng reference, cache key hoặc registry, cần xem contract. Không giả định wrapper có cùng identity với inner object.

### 14.4. Configuration drift

Hai nơi có thể lắp cùng store theo thứ tự khác nhau. Dùng factory/configuration tập trung và test wiring để tránh một môi trường quên encryption hoặc audit.

## 15. Kế hoạch refactor từ inheritance sang composition

Không cần viết lại toàn bộ hierarchy trong một bước. Có thể chuyển dần:

1. **Liệt kê contract công khai:** method nào caller đang dùng và guarantee nào phải giữ?
2. **Liệt kê subclass và override:** mỗi subclass thêm capability, thay semantics hay chỉ tái sử dụng code?
3. **Tách capability độc lập:** encryption, compression, cache, audit có contract riêng không?
4. **Tạo interface nhỏ:** chỉ công bố các thao tác mà caller cần.
5. **Tạo adapter cho implementation cơ sở:** chuyển contract sang cloud client hoặc SDK.
6. **Tạo decorator/collaborator:** mỗi object thêm một trách nhiệm và ủy quyền rõ.
7. **Lắp composition tại một điểm:** factory hoặc composition root.
8. **Chuyển caller theo từng nhóm:** giữ adapter cũ tạm thời nếu cần compatibility.
9. **So sánh behavior và side effect:** dữ liệu lưu, dữ liệu đọc, audit, cache và lỗi.
10. **Xóa hierarchy cũ khi không còn consumer:** tránh duy trì hai đường behavior lâu dài.

## 16. Test trước và sau khi thay hierarchy

Test phải bảo vệ contract, không khóa cách triển khai bằng inheritance hay composition.

### 16.1. Contract test cho BlobStore

Một bộ contract test có thể chạy với CloudBlobStore, InMemoryBlobStore và composition đầy đủ:

~~~ts
async function verifyBlobStoreContract(store: BlobStore): Promise<void> {
  const key = "contract-test";
  const value = new Uint8Array([1, 2, 3, 4]);

  await store.put(key, value);
  const loaded = await store.get(key);

  if (loaded === null) throw new Error("EXPECTED_BLOB");
  if (loaded.length !== value.length) throw new Error("LENGTH_MISMATCH");
  if (loaded.some((byte, index) => byte !== value[index])) {
    throw new Error("CONTENT_MISMATCH");
  }

  await store.delete(key);
  const deleted = await store.get(key);
  if (deleted !== null) throw new Error("EXPECTED_DELETED_BLOB");
}
~~~

Chạy cùng contract test trên nhiều implementation giúp xác minh substitutability. Với store có cache hoặc audit, cần test thêm failure semantics và consistency.

### 16.2. Unit test cho codec

~~~ts
async function verifyCodec(codec: DataCodec): Promise<void> {
  const input = new Uint8Array([10, 20, 30]);
  const encoded = await codec.encode(input);
  const decoded = await codec.decode(encoded);

  if (decoded.length !== input.length) {
    throw new Error("DECODE_LENGTH_MISMATCH");
  }
  if (decoded.some((byte, index) => byte !== input[index])) {
    throw new Error("DECODE_CONTENT_MISMATCH");
  }
}
~~~

Codec phải round-trip dữ liệu hợp lệ. Với encryption có random nonce, không assert encoded bytes luôn giống nhau; assert decode trả đúng plaintext và metadata cần thiết được lưu cùng payload.

### 16.3. Test thứ tự wrapper

Nếu audit cần ghi cả cache hit, test composition với cache đã có dữ liệu và xác minh AuditSink vẫn nhận event. Nếu audit chỉ đo cloud access, đặt wrapper ở adapter boundary và test không ghi khi cache hit. Test phải phản ánh semantics đã chọn.

### 16.4. Test failure

- Cache set thất bại sau cloud put: operation chính được coi thành công hay lỗi?
- Audit thất bại sau put: dữ liệu đã được ghi; caller có được retry không?
- Codec decrypt thất bại: trả lỗi corruption hay null?
- Cloud timeout sau upload: có idempotency hoặc operation lookup không?
- Delete thành công nhưng cache invalidation thất bại: dữ liệu cũ có thể được trả về không?

Đây là các contract cần quyết định trước khi merge.

## 17. Giữ inheritance khi nó thể hiện subtype thật

Không cần thay mọi extends bằng constructor injection. Giữ kế thừa khi:

- Lớp con có thể thay thế lớp cha theo contract.
- Lớp cha là abstraction domain ổn định, không chỉ là nơi chứa helper.
- Subclass thêm specialization hợp lý mà không vô hiệu hóa behavior.
- Các invariant và lifecycle phù hợp giữa base và subtype.
- Số biến thể và chiều mở rộng không tạo tổ hợp khó kiểm soát.

Ví dụ Circle và Rectangle implement Shape.area() là quan hệ capability hợp lý. Một PremiumCustomer có thể là subtype của Customer nếu mọi nơi nhận Customer vẫn hoạt động đúng và premium chỉ mở rộng behavior theo contract. Nhưng nếu “premium” chỉ là một quyền lợi có thể bật/tắt độc lập, một LoyaltyPolicy hoặc set capability có thể phù hợp hơn.

## 18. Các trường hợp composition không giải quyết được vấn đề

### 18.1. Sai invariant vẫn sai dù đã dùng composition

Nếu RefundPolicy được inject nhưng không kiểm tra số tiền đã refund, composition chỉ di chuyển bug sang object khác. Test invariant vẫn cần thiết.

### 18.2. Tách interface quá nhỏ

Tạo interface cho mọi method có thể khiến caller phải inject nhiều object và khó hiểu contract tổng thể. Nhóm capability theo consumer và lý do thay đổi.

### 18.3. Wrapper chỉ chuyển tiếp

Một wrapper không thêm policy, validation, mapping, observability hay boundary có thể là Middle Man. Cân nhắc inline.

### 18.4. Cấu hình object graph không kiểm soát

Nếu mỗi module tự lắp codec/cache/audit theo thứ tự riêng, behavior không nhất quán. Dùng factory và test composition root.

### 18.5. Dùng composition chỉ để tránh kế thừa dù domain subtype rõ

Nếu subtype contract ổn định, tạo nhiều collaborator chỉ để mô phỏng một quan hệ subtype đơn giản có thể tăng độ phức tạp không cần thiết.

## 19. Review các code smell liên quan

| Smell | Dấu hiệu trong hierarchy | Hướng điều tra |
| --- | --- | --- |
| **Large Class** | Base class chứa nhiều hook, flag và helper cho nhiều subtype | Tìm nhóm capability/lý do thay đổi độc lập |
| **Long Method** | Override dài, gọi super rồi sửa nhiều bước | Xác định behavior nào có contract riêng |
| **Duplicate Code** | Nhiều subclass copy cùng phần setup hoặc xử lý | So sánh semantics; có thể dùng collaborator chung |
| **Feature Envy** | Subclass đọc nhiều state protected của base hoặc object khác | Xác định owner của invariant |
| **Shotgun Surgery** | Thêm capability buộc sửa nhiều subclass | Xác định các chiều biến thiên độc lập |
| **Inappropriate Inheritance** | Subclass vô hiệu hóa method hoặc tăng precondition | Kiểm tra substitutability/LSP |
| **Middle Man** | Wrapper chỉ forward, không có contract riêng | Inline hoặc hợp nhất nếu không thêm giá trị |

Không kết luận chỉ từ số lớp hoặc số override. Xem caller, contract và lịch sử thay đổi để xác định rủi ro.

## 20. Tình huống review: chọn giữ hay thay inheritance

Khi review một hierarchy, hãy đặt các câu hỏi:

1. Lớp con có thể thay thế lớp cha trong mọi caller hợp lệ không?
2. Có method nào bị override để throw, return dummy hoặc no-op không?
3. Subclass có cần protected field hoặc gọi super theo thứ tự đặc biệt không?
4. Các subclass khác nhau vì subtype domain hay vì capability có thể kết hợp?
5. Thêm một capability mới có cần tạo nhiều tổ hợp class không?
6. Có thể mô tả behavior qua interface nhỏ và collaborator không?
7. Thứ tự composition có làm thay đổi semantics không?
8. Ai sở hữu lifecycle và resource của inner object?
9. Test contract có thể chạy trên nhiều implementation không?
10. Có thể chuyển từng caller mà vẫn giữ compatibility không?

### 20.1. Mẫu review comment

> EncryptedCloudStore đang kế thừa BaseCloudStore và override cả put/get để mã hóa. Khi thêm cache và compression, mỗi tổ hợp sẽ cần subclass mới hoặc override thêm hook. Hai capability này có thể thay đổi độc lập với cloud backend không? Nếu có, một BlobStore contract cùng các decorator/codec được lắp ở composition root có thể giảm class explosion. Cần giữ contract round-trip và xác định cache lưu plaintext hay ciphertext.

Comment này nêu vị trí, tác động dự đoán, giả thuyết và điều cần xác minh thay vì yêu cầu “đổi sang composition” một cách chung chung.

## 21. Bài tập tình huống và gợi ý lời giải

### Bài 1. Subclass vô hiệu hóa một method

ReadOnlyBlobStore extends BlobStore nhưng override delete() để throw READ_ONLY.

**Gợi ý:** Nếu BlobStore contract hứa delete có thể thực hiện, subtype không thay thế được. Tách BlobReader và BlobWriter capability; caller chỉ cần đọc nhận BlobReader.

### Bài 2. Subclass chỉ tái sử dụng helper

InvoiceService extends BaseRepository chỉ để dùng method parseCurrency(), nhưng phải gọi constructor và kế thừa các method database không liên quan.

**Gợi ý:** Tách parseCurrency thành function/value object hoặc collaborator nhỏ. Không kế thừa repository chỉ để lấy helper.

### Bài 3. Thêm encryption tạo nhiều class kết hợp

Hệ thống có CloudStore, LocalStore, EncryptedCloudStore, EncryptedLocalStore, CachedCloudStore và CachedEncryptedCloudStore.

**Gợi ý:** Xác định storage backend và encryption/cache là các chiều độc lập. Dùng BlobStore contract, adapter backend và decorator/codec; test thứ tự composition và semantics cache.

### Bài 4. Square kế thừa MutableRectangle

Caller đặt width rồi height; Square đồng bộ hai cạnh và làm area khác kỳ vọng.

**Gợi ý:** Contract mutable rectangle cho phép hai chiều độc lập. Dùng Shape capability hoặc immutable geometry thay vì subtype không giữ postcondition.

### Bài 5. Base class có nhiều protected hook

Các subclass phụ thuộc thứ tự beforeSave, transform, afterSave. Một thay đổi base khiến một subclass không ghi audit.

**Gợi ý:** Đây là fragile base class. Xác định capability độc lập, đưa transform/audit thành collaborator có contract và lắp ghép rõ ràng. Giữ test thứ tự side effect.

### Bài 6. Composition có wrapper quá nhiều

Một request đi qua mười wrapper, nhiều wrapper chỉ forward.

**Gợi ý:** Review từng wrapper xem có thêm policy, contract, side effect hoặc observability không. Inline Middle Man; nhóm các bước thuần vào codec/policy nếu có cohesion.

### Bài 7. Strategy cho một thuật toán duy nhất

Một function tính phí ổn định được bọc trong interface và class chỉ để có thể mock.

**Gợi ý:** Dùng function thuần nếu không có biến thể hoặc boundary thực. Test trực tiếp input/output; không cần interface giả tạo.

### Bài 8. Audit và storage không cùng transaction

Cloud put thành công nhưng audit sink timeout. Caller retry và ghi blob lần nữa.

**Gợi ý:** Quyết định audit là best-effort hay bắt buộc. Nếu bắt buộc và cần atomic semantics, dùng durable outbox/log hoặc operation idempotent; không giả định hai hệ thống có transaction chung.

### Bài 9. Cache lưu plaintext

EncodedBlobStore bọc CachedBlobStore, nên cache nhận bytes đã mã hóa hay plaintext?

**Gợi ý:** Trong thứ tự wrapper cần phân tích chính xác: EncodedBlobStore encode trước khi gọi inner CachedBlobStore, vì vậy cache lưu representation đã encode. Nếu đảo thứ tự, cache có thể giữ plaintext. Đánh giá security, latency và invalidation.

### Bài 10. Inheritance thể hiện subtype ổn định

Circle và Rectangle implement Shape.area(); caller chỉ cần diện tích và không gọi setter.

**Gợi ý:** Có thể giữ interface/subtype vì contract nhỏ và substitutability hợp lý. Không thay bằng composition chỉ để tuân theo khẩu hiệu “composition over inheritance”.

## 22. Checklist trước khi thay inheritance

**Hợp đồng và subtype**

1. Subclass có giữ precondition, postcondition và invariant của base không?
2. Có method nào bị throw/no-op hoặc tăng điều kiện đầu vào không?
3. Caller có phải kiểm tra subtype cụ thể để dùng đúng không?

**Trách nhiệm và biến thiên**

4. Kế thừa mô tả quan hệ domain hay chỉ tái sử dụng code?
5. Những capability nào thay đổi độc lập?
6. Thêm một biến thể mới có làm tăng class combination không?
7. Base class có protected state/hook khiến subclass phụ thuộc implementation không?

**Composition**

8. Có contract nhỏ mà caller thực sự cần không?
9. Mỗi collaborator/decorator có trách nhiệm riêng không?
10. Thứ tự wrapper có thay đổi security, audit, cache hoặc error semantics không?
11. Ai sở hữu lifecycle và resource cleanup?
12. Composition root có tập trung và dễ kiểm tra không?

**Kiểm chứng và migration**

13. Test contract có chạy trên implementation cũ và mới không?
14. Test failure/side effect và thứ tự gọi đã có chưa?
15. Có thể chuyển caller theo từng bước và rollback không?
16. Khi nào xóa hierarchy cũ và làm sao biết không còn consumer?

## 23. Tổng kết

Thay kế thừa không phù hợp bằng composition khi quan hệ subtype không giữ được hợp đồng, khi subclass chỉ tái sử dụng implementation hoặc khi các capability độc lập bị ghép thành một cây class nhiều tổ hợp. Hãy bắt đầu bằng contract, invariant và caller; xác định liệu một subtype có thật sự thay thế được base type hay không, và các chiều biến thiên có thuộc về những trách nhiệm riêng.

Composition cho phép ghép capability qua interface, delegation, Strategy, Decorator và Adapter. Cách này giảm phụ thuộc vào protected state và tránh class explosion, nhưng cần quản lý thứ tự wrapper, lifecycle, configuration, error semantics và delegation chain. Không tạo abstraction nếu nó chỉ chuyển tiếp; cũng không xóa inheritance khi subtype domain có contract ổn định.

Một refactor tốt giữ nguyên behavior được cam kết, làm rõ owner và cho phép thay đổi một capability mà không buộc sửa những capability không liên quan. Hãy xác minh bằng contract test, test side effect và lịch sử thay đổi; chuyển từng caller rồi mới xóa hierarchy cũ. **Composition là một lựa chọn thiết kế có lý do, không phải quy tắc thay thế mọi inheritance.**
