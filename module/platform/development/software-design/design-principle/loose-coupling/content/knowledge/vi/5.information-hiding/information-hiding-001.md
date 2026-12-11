# Ẩn quyết định thiết kế dễ thay đổi phía sau hợp đồng

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích information hiding (che giấu thông tin) và mối liên hệ của nó với encapsulation, abstraction và loose coupling.
- Nhận diện các quyết định triển khai có khả năng thay đổi và có thể gây tác động dây chuyền.
- Thiết kế hợp đồng công khai thể hiện nhu cầu của bên sử dụng, đồng thời giữ chi tiết biến động bên trong module.
- Dùng dependency inversion, dependency injection và kiểm thử ranh giới để thay thế triển khai có kiểm soát.
- Đánh giá khi nào nên che giấu một quyết định và khi nào abstraction tạo thêm chi phí không cần thiết.

## 1. Information hiding là gì?

Trong quá trình phát triển phần mềm, nhiều quyết định được đưa ra để biến yêu cầu thành một triển khai cụ thể: chọn cơ sở dữ liệu, định dạng lưu trữ, thuật toán, thư viện, giao thức, cách đặt tên tệp, chính sách cache hoặc cách retry khi có lỗi. Những quyết định này có thể thay đổi khi hệ thống mở rộng, nhà cung cấp đổi chính sách hoặc nhóm tìm được cách triển khai phù hợp hơn.

**Information hiding (che giấu thông tin)** là nguyên tắc tổ chức module sao cho các quyết định thiết kế dễ thay đổi được giữ bên trong module sở hữu chúng. Thành phần khác tương tác với module qua một hợp đồng công khai mô tả khả năng và hành vi cần thiết. Bên sử dụng không cần biết module đã thực hiện công việc bằng thuật toán, thư viện hay cấu trúc dữ liệu nào.

Ví dụ, một dịch vụ cần lưu trữ hóa đơn. Nhu cầu nghiệp vụ của nó là lưu một hóa đơn và lấy lại hóa đơn theo mã. Dịch vụ đó không cần biết hóa đơn được ghi thành JSON trên đĩa, lưu trong cơ sở dữ liệu quan hệ hay đặt trong object storage. Cách lưu là quyết định triển khai của module lưu trữ.

Khi quyết định này được che giấu đúng cách, thay đổi từ lưu tệp sang object storage chủ yếu tác động đến module lưu trữ. Các quy tắc tạo hóa đơn và xử lý đơn hàng vẫn làm việc với cùng hợp đồng.

Điểm cốt lõi là **che giấu quyết định dễ thay đổi, không che giấu ý nghĩa mà bên sử dụng cần hiểu**. Hợp đồng vẫn phải nói rõ thao tác làm gì, đầu vào và đầu ra có ý nghĩa gì, lỗi nào có thể xảy ra và những cam kết quan trọng nào được bảo đảm.

## 2. Vì sao cần che giấu quyết định dễ thay đổi?

Khi một quyết định triển khai bị lộ ra ngoài module, nhiều thành phần có thể bắt đầu phụ thuộc vào nó. Ví dụ, nếu nhiều lớp tự ghép đường dẫn tệp hóa đơn theo quy tắc `year/month/invoiceId.json`, quy tắc đặt tên và định dạng JSON đã trở thành một phần của hợp đồng ngầm. Đổi sang một cấu trúc lưu trữ khác buộc phải sửa tất cả nơi đang ghép đường dẫn hoặc đọc tệp.

Việc che giấu quyết định phù hợp giúp:

- **Giới hạn phạm vi thay đổi:** một quyết định có một nơi sở hữu rõ ràng; thay đổi triển khai ít lan sang các thành phần khác.
- **Giảm hiểu biết không cần thiết:** bên sử dụng chỉ cần hiểu hợp đồng, không cần học chi tiết SDK, schema hoặc thuật toán nội bộ.
- **Hỗ trợ thay thế:** có thể cung cấp triển khai khác cho môi trường kiểm thử, môi trường production hoặc nhà cung cấp mới.
- **Bảo vệ bất biến:** module có thể kiểm soát cách dữ liệu được tạo, lưu và cập nhật để các bên khác không làm sai trạng thái.
- **Tạo điều kiện kiểm thử:** bên sử dụng có thể được kiểm thử với một triển khai giả của hợp đồng; adapter được kiểm thử riêng với hệ thống bên ngoài.

Che giấu thông tin không bảo đảm rằng mọi thay đổi chỉ sửa một tệp. Một thay đổi có thể làm thay đổi hiệu năng, độ tin cậy, khả năng quan sát hoặc ngữ nghĩa của hợp đồng. Mục tiêu là làm cho tác động dễ xác định và giữ nó trong phạm vi các thành phần thực sự chịu trách nhiệm.

## 3. Phân biệt information hiding, encapsulation và abstraction

Ba khái niệm thường đi cùng nhau nhưng trả lời những câu hỏi khác nhau:

| Khái niệm | Câu hỏi chính | Vai trò |
| --- | --- | --- |
| Encapsulation (đóng gói) | Ai được truy cập và thay đổi trạng thái hoặc hành vi bên trong? | Giới hạn truy cập, bảo vệ dữ liệu và bất biến. |
| Abstraction (trừu tượng hóa) | Bên sử dụng cần biết khả năng nào? | Đưa ra mô hình hoặc hợp đồng đơn giản ở mức phù hợp. |
| Information hiding (che giấu thông tin) | Quyết định thiết kế nào nên được giữ bên trong ranh giới? | Ngăn chi tiết có khả năng thay đổi lan thành phụ thuộc của nhiều module. |

Ví dụ, một lớp `InvoiceArchive` có thể đóng gói client kết nối và thông tin bucket. Interface `InvoiceArchive` trừu tượng hóa khả năng lưu và đọc hóa đơn. Quyết định dùng object storage, tên object key và cách tuần tự hóa được che giấu bên trong adapter.

Một lớp có trường `private` chưa chắc đã áp dụng information hiding tốt. Nếu interface công khai trả về đường dẫn nội bộ hoặc yêu cầu caller tự tạo JSON theo schema của nhà cung cấp, quyết định triển khai vẫn bị lộ. Ngược lại, một interface cũng không tự động tạo ra che giấu thông tin nếu nó chỉ đổi tên phương thức của SDK bên ngoài mà vẫn để lộ cùng kiểu dữ liệu và lỗi đặc thù.

## 4. Nhận diện quyết định nào nên được che giấu

Không phải mọi chi tiết đều cần một interface riêng. Hãy tìm những quyết định có khả năng thay đổi hoặc gây tác động lớn nếu bị lan rộng.

### 4.1. Những quyết định thường biến động

- **Công nghệ lưu trữ:** loại cơ sở dữ liệu, nhà cung cấp object storage, schema, cách phân vùng và chỉ mục.
- **Định dạng và giao thức:** JSON hay binary, REST hay messaging, cách mã hóa, version header và schema thông điệp.
- **Thư viện và SDK:** client của nhà cung cấp, thư viện xác thực, parser hoặc bộ chuyển đổi.
- **Chiến lược thực thi:** thuật toán tìm kiếm, cache, batching, retry, backoff hoặc giới hạn concurrency.
- **Cấu hình môi trường:** endpoint, timeout, tên bucket, credential, feature flag và lựa chọn adapter.
- **Cách tổ chức nội bộ:** cấu trúc dữ liệu, tên tệp, thứ tự các bước và cách chia lớp bên trong module.

### 4.2. Đánh giá mức độ biến động và phạm vi ảnh hưởng

Với mỗi quyết định, hãy tự hỏi:

1. Quyết định này có thể thay đổi do yêu cầu, quy mô, nhà cung cấp hoặc môi trường không?
2. Nếu thay đổi, có bao nhiêu thành phần đang cần biết chi tiết này?
3. Các thành phần đó có cùng một lý do phải thay đổi không?
4. Quyết định có thuộc quyền sở hữu của một module hoặc nhóm cụ thể không?
5. Có thể mô tả nhu cầu của caller bằng một hợp đồng nhỏ và ổn định không?

Một quyết định càng dễ thay đổi và càng có nhiều nơi đang phụ thuộc trực tiếp thì càng đáng được xem xét để che giấu. Tuy nhiên, nếu abstraction khiến hợp đồng trở nên mơ hồ hoặc phải chuyển tiếp hàng loạt tham số kỹ thuật, cần thiết kế lại ranh giới.

### 4.3. Không che giấu quy tắc nghiệp vụ khỏi người sở hữu nó

Information hiding không có nghĩa là gom mọi thứ vào một interface chung rồi gọi là chi tiết nội bộ. Quy tắc nghiệp vụ như điều kiện một hóa đơn được phát hành, quyền hoàn tiền hoặc cách xác định khách hàng đủ điều kiện nhận ưu đãi là những quyết định mà domain cần biểu đạt rõ.

Ta có thể che giấu cách lưu trạng thái hóa đơn, nhưng không nên che giấu trạng thái hợp lệ của hóa đơn nếu các quy tắc nghiệp vụ cần kiểm tra nó. Ta có thể che giấu SDK gửi email, nhưng hợp đồng vẫn cần thể hiện việc gửi thông báo có thể thất bại và bên gọi cần xử lý kết quả đó.

## 5. Ví dụ: che giấu cách lưu trữ hóa đơn

Giả sử `InvoiceService` tạo hóa đơn sau khi đơn hàng được thanh toán. Ứng dụng cần lưu hóa đơn để người dùng có thể xem lại sau này.

### 5.1. Thiết kế để lộ quyết định triển khai

Trong cách làm liên kết chặt, dịch vụ nghiệp vụ tự sử dụng SDK và cấu trúc lưu trữ cụ thể:

```ts
class InvoiceService {
  constructor(private readonly storageClient: ObjectStorageClient) {}

  async archive(invoice: Invoice): Promise<void> {
    const objectKey = `invoices/${invoice.year}/${invoice.id}.json`;
    const body = JSON.stringify(invoice);

    await this.storageClient.putObject({
      bucket: "company-invoices",
      key: objectKey,
      body,
      contentType: "application/json",
    });
  }
}
```

`InvoiceService` đang biết tên bucket, quy tắc object key, định dạng JSON và API `putObject` của SDK. Nếu chuyển sang cơ sở dữ liệu quan hệ hoặc thay đổi cấu trúc lưu trữ, dịch vụ nghiệp vụ phải sửa theo. Các quyết định kỹ thuật đã lọt vào module sở hữu quy tắc phát hành hóa đơn.

### 5.2. Xác định hợp đồng theo nhu cầu của ứng dụng

Ứng dụng thực sự cần một khả năng: lưu hóa đơn và truy xuất hóa đơn theo mã. Ta định nghĩa port ở mức nghiệp vụ:

```ts
type InvoiceId = string;

type ArchivedInvoice = {
  id: InvoiceId;
  issuedAt: Date;
  customerId: string;
  totalMinorUnits: bigint;
  currency: string;
};

interface InvoiceArchive {
  save(invoice: ArchivedInvoice): Promise<void>;
  findById(id: InvoiceId): Promise<ArchivedInvoice | null>;
}
```

Hợp đồng không nói đến bucket, object key, JSON hoặc SQL. Nó thể hiện điều mà ứng dụng cần và định nghĩa kết quả khi không tìm thấy hóa đơn.

### 5.3. Đưa quyết định triển khai vào adapter

Một adapter object storage thực hiện hợp đồng và giữ các quyết định cụ thể bên trong:

```ts
class ObjectStorageInvoiceArchive implements InvoiceArchive {
  constructor(
    private readonly client: ObjectStorageClient,
    private readonly bucket: string,
  ) {}

  async save(invoice: ArchivedInvoice): Promise<void> {
    const key = this.objectKey(invoice.id);
    const body = encodeInvoice(invoice);

    await this.client.putObject({
      bucket: this.bucket,
      key,
      body,
      contentType: "application/json",
    });
  }

  async findById(id: InvoiceId): Promise<ArchivedInvoice | null> {
    const object = await this.client.getObject({
      bucket: this.bucket,
      key: this.objectKey(id),
    });

    if (object === null) return null;
    return decodeInvoice(object.body);
  }

  private objectKey(id: InvoiceId): string {
    return `invoices/${id}.json`;
  }
}
```

`ObjectStorageClient`, `encodeInvoice` và `decodeInvoice` đại diện cho SDK và bộ chuyển đổi của adapter. Trong hệ thống thật, adapter cần xử lý timeout, lỗi truy cập, tính nhất quán và khả năng tương thích schema phù hợp với hợp đồng đã công bố.

`InvoiceService` giờ chỉ cần hợp đồng:

```ts
class InvoiceService {
  constructor(private readonly archive: InvoiceArchive) {}

  async issue(invoice: ArchivedInvoice): Promise<void> {
    // Kiểm tra điều kiện phát hành và các quy tắc nghiệp vụ.
    await this.archive.save(invoice);
  }
}
```

Luồng phụ thuộc có thể hình dung như sau:

```mermaid
flowchart LR
    S[InvoiceService] -->|dùng hợp đồng| P[InvoiceArchive]
    A[ObjectStorageInvoiceArchive] -.->|hiện thực| P
    B[SqlInvoiceArchive] -.->|cũng có thể hiện thực| P
    C[Composition root] --> S
    C --> A
```

`InvoiceService` phụ thuộc vào khả năng lưu trữ hóa đơn. Adapter phụ thuộc vào SDK và định dạng cụ thể. Composition root quyết định triển khai nào được lắp ghép cho môi trường hiện tại.

## 6. Dùng Dependency Inversion và Dependency Injection để giữ ranh giới

Information hiding xác định quyết định nào cần được giữ bên trong module. Dependency Inversion Principle (DIP) giúp định hướng phụ thuộc để logic cấp cao không phụ thuộc trực tiếp vào chi tiết cấp thấp. Dependency Injection (DI) là cách cung cấp triển khai từ bên ngoài.

Trong ví dụ hóa đơn:

- `InvoiceService` là logic cấp cao, chứa quy tắc phát hành hóa đơn.
- `InvoiceArchive` là hợp đồng phản ánh nhu cầu của logic cấp cao.
- `ObjectStorageInvoiceArchive` là chi tiết cấp thấp, phụ thuộc vào SDK và định dạng lưu trữ.
- Composition root tạo adapter và truyền nó vào `InvoiceService`.

Ví dụ lắp ghép:

```ts
const archive = new ObjectStorageInvoiceArchive(
  createObjectStorageClient(configuration),
  configuration.invoiceBucket,
);

const invoiceService = new InvoiceService(archive);
```

Trong kiểm thử, có thể thay adapter bằng một triển khai giả:

```ts
class InMemoryInvoiceArchive implements InvoiceArchive {
  private readonly invoices = new Map<InvoiceId, ArchivedInvoice>();

  async save(invoice: ArchivedInvoice): Promise<void> {
    this.invoices.set(invoice.id, invoice);
  }

  async findById(id: InvoiceId): Promise<ArchivedInvoice | null> {
    return this.invoices.get(id) ?? null;
  }
}
```

DI làm cho việc lựa chọn triển khai diễn ra ở một điểm. Tuy nhiên, chỉ tiêm một lớp cụ thể qua constructor chưa chắc đã che giấu thông tin. Hợp đồng phải nằm ở đúng mức khái niệm của bên sử dụng và không làm lộ các chi tiết mà nó muốn che giấu.

## 7. Kiểm chứng một quyết định đã được che giấu tốt chưa

Hãy chọn một kịch bản thay đổi có khả năng xảy ra và kiểm tra phạm vi ảnh hưởng.

Giả sử nhóm muốn chuyển từ object storage sang cơ sở dữ liệu quan hệ vì cần truy vấn hóa đơn theo khách hàng. Với thiết kế có `InvoiceArchive`, ta có thể xây dựng `SqlInvoiceArchive` và thay cấu hình lắp ghép. `InvoiceService` vẫn gọi `save()` và `findById()`.

Để đánh giá ranh giới, hãy kiểm tra:

1. **Số nơi phải biết chi tiết:** có bao nhiêu module cần biết SQL, tên bucket hoặc cấu trúc object key?
2. **Hợp đồng có giữ ngữ nghĩa không:** `save()` hoàn tất khi dữ liệu đã được ghi bền vững hay chỉ khi request được tiếp nhận? `findById()` trả `null` khi không tồn tại hay ném lỗi?
3. **Mô hình dữ liệu có bị rò rỉ không:** caller có phải tự serialize, ghép key hoặc chuyển đổi schema không?
4. **Bất biến nằm ở đâu:** quy tắc phát hành hóa đơn có còn do `InvoiceService` hoặc domain model bảo vệ không?
5. **Adapter mới có tương thích không:** kiểu tiền, múi giờ, thứ tự, tính duy nhất và xử lý lỗi có giữ đúng cam kết không?
6. **Kiểm thử nào chứng minh thay đổi:** unit test của dịch vụ, contract test của adapter và integration test với cơ sở dữ liệu có xác nhận hành vi cần thiết không?

Nếu thay adapter mà phải sửa nhiều lớp nghiệp vụ vì chúng đang dùng object key hoặc JSON, quyết định lưu trữ chưa được che giấu đầy đủ. Nếu chỉ thay adapter nhưng phát sinh khác biệt về ngữ nghĩa như độ bền dữ liệu hoặc xử lý lỗi, hợp đồng cần được làm rõ trước khi coi hai triển khai là thay thế được.

## 8. Hợp đồng tốt cần ổn định và đủ rõ

Hợp đồng là ranh giới giữa điều bên sử dụng cần biết và điều module sở hữu. Một hợp đồng tốt có các đặc điểm:

- **Hướng vào nhu cầu caller:** tên phương thức và dữ liệu biểu đạt công việc ở ngôn ngữ của ứng dụng, không sao chép API của SDK.
- **Nhỏ và có trách nhiệm:** chỉ công khai các thao tác cần thiết cho vai trò của module.
- **Có ngữ nghĩa xác định:** mô tả điều kiện đầu vào, kết quả, trường hợp không tìm thấy, lỗi và tác dụng phụ.
- **Ổn định trước thay đổi triển khai:** thay thư viện, thuật toán hoặc công nghệ không buộc caller đổi nếu hành vi được cam kết vẫn giữ nguyên.
- **Có thể kiểm thử:** có thể tạo fake hoặc stub để kiểm tra caller và có thể xác minh adapter tuân thủ hợp đồng.

Ví dụ, nếu `InvoiceArchive.save()` có thể ghi trùng khi được gọi lại, caller cần biết điều đó. Nếu adapter bảo đảm thao tác idempotent theo `InvoiceId`, cam kết này nên được ghi trong hợp đồng và kiểm thử. Không nên để hành vi quan trọng phụ thuộc vào một chi tiết mà chỉ người viết adapter biết.

Tránh hợp đồng quá tổng quát như `execute(command: unknown): Promise<unknown>` nếu caller cần hiểu rõ khả năng cụ thể. Tránh hợp đồng phản chiếu toàn bộ SDK như `putObject(bucket, key, body, metadata, options)` khi ứng dụng chỉ cần lưu hóa đơn. Cả hai cách đều làm ranh giới khó hiểu hoặc để lộ quyết định triển khai.

## 9. Những sai lầm thường gặp

**Che giấu quá nhiều.** Nếu mọi thao tác đều đi qua một interface tổng quát, người đọc khó biết hệ thống đang làm gì và lỗi phát sinh ở đâu. Chỉ che giấu quyết định có khả năng thay đổi hoặc cần được bảo vệ sau ranh giới có ý nghĩa.

**Che giấu sai thứ.** Nếu module lưu trữ quyết định cả quy tắc hóa đơn có được phát hành hay không, ranh giới đã lấy mất trách nhiệm của domain. Hãy che giấu cách lưu, giữ quy tắc phát hành ở nơi sở hữu nghiệp vụ.

**Interface trùng khít với SDK.** Việc đổi `S3Client.putObject()` thành `StoragePort.putObject()` chưa chắc có ích nếu bucket, object key, content type và response đặc thù vẫn đi qua mọi lớp. Hợp đồng nên thể hiện khả năng của ứng dụng, ví dụ `InvoiceArchive.save(invoice)`.

**Hợp đồng không mô tả lỗi và bảo đảm.** Hai adapter có cùng phương thức nhưng một adapter trả về trước khi ghi bền vững, adapter kia chỉ trả về khi đã ghi xong. Nếu caller dựa vào một ý nghĩa cụ thể, khác biệt này có thể gây lỗi dù chữ ký giống nhau.

**Tạo abstraction trước khi có lý do.** Một thư viện ổn định, chỉ dùng tại một nơi và không có khả năng thay đổi đáng kể có thể chưa cần một tầng interface riêng. Abstraction làm tăng số khái niệm và chi phí bảo trì; lợi ích phải tương xứng với rủi ro được che giấu.

**Không kiểm thử adapter.** Unit test với fake chứng minh caller dùng hợp đồng đúng cách, nhưng không chứng minh adapter thật tuân thủ hợp đồng. Cần contract test và integration test phù hợp.

## 10. Các mức kiểm thử cho ranh giới được che giấu

Nên kiểm thử cả phía sử dụng và phía triển khai:

| Mức kiểm thử | Điều cần xác minh | Ví dụ với `InvoiceArchive` |
| --- | --- | --- |
| Unit test của caller | Quy tắc nghiệp vụ gọi hợp đồng đúng và phản ứng với kết quả/lỗi phù hợp. | `InvoiceService` chỉ lưu sau khi hóa đơn thỏa điều kiện phát hành. |
| Contract test | Mọi adapter tuân thủ cùng ngữ nghĩa công khai. | Cả object storage và SQL adapter đều lưu, đọc, xử lý không tìm thấy và lỗi theo cam kết. |
| Integration test | Adapter kết nối đúng với công nghệ thực tế. | Kiểm tra cấu hình bucket, quyền truy cập hoặc transaction của cơ sở dữ liệu. |
| Composition root test | Triển khai đúng được lựa chọn và tiêm vào caller. | Môi trường production dùng adapter đã cấu hình; môi trường test dùng adapter giả. |

Một fake nên mô phỏng ngữ nghĩa của hợp đồng, không cần mô phỏng chi tiết nội bộ của adapter. Ngược lại, integration test nên kiểm tra các đặc tính không thể chứng minh bằng fake, như encoding, quyền truy cập, độ bền dữ liệu và giao dịch.

## 11. Quy trình che giấu một quyết định thiết kế

Khi thấy một quyết định triển khai đang bị nhiều thành phần sử dụng trực tiếp, hãy tiến hành theo các bước:

1. **Gọi tên quyết định:** ví dụ “định dạng lưu hóa đơn” hoặc “nhà cung cấp lưu trữ”. Tránh bắt đầu bằng tên interface dự kiến.
2. **Xác định chủ sở hữu:** quyết định thuộc module nào và module đó đang phục vụ nhu cầu gì?
3. **Tìm caller và chi tiết bị lộ:** liệt kê nơi đang dùng tên bucket, schema, SDK, thuật toán hoặc cấu hình cụ thể.
4. **Xác định hợp đồng ở mức nhu cầu:** mô tả thao tác, đầu vào, đầu ra, lỗi và cam kết mà caller thực sự cần.
5. **Đóng gói triển khai:** chuyển SDK, chuyển đổi dữ liệu, cấu hình và thuật toán vào adapter hoặc module sở hữu.
6. **Đưa phụ thuộc từ bên ngoài:** dùng constructor injection hoặc composition root để lựa chọn implementation.
7. **Kiểm thử ranh giới:** kiểm thử caller với fake, adapter với contract test và công nghệ thật bằng integration test khi cần.
8. **Thử một kịch bản thay đổi:** thay provider, schema hoặc thuật toán trong môi trường thử nghiệm và quan sát những phần phải sửa.
9. **Đánh giá lại chi phí:** xác nhận ranh giới giảm phụ thuộc mà vẫn giữ trách nhiệm rõ ràng, không tạo thêm lớp trung gian vô ích.

## 12. Checklist review

- Quyết định nào có khả năng thay đổi đang được che giấu?
- Có nhiều thành phần đang phụ thuộc vào chi tiết triển khai cụ thể không?
- Hợp đồng công khai có mô tả đúng nhu cầu của caller không?
- Hợp đồng có để lộ tên SDK, schema, đường dẫn, bucket hoặc thuật toán nội bộ không?
- Quy tắc nghiệp vụ và bất biến vẫn nằm ở module sở hữu chúng chứ?
- Lỗi, timeout, tính nhất quán và tác dụng phụ có được mô tả đủ rõ không?
- Việc lựa chọn triển khai có tập trung ở composition root hoặc registry dễ truy vết không?
- Có thể thay implementation bằng fake hoặc adapter khác mà caller không cần biết chi tiết không?
- Có unit test, contract test và integration test phù hợp cho hai phía của ranh giới không?
- Một kịch bản thay đổi cụ thể có cho thấy phạm vi ảnh hưởng được giới hạn như dự kiến không?

Che giấu quyết định thiết kế dễ thay đổi phía sau hợp đồng giúp các module giữ quyền sở hữu rõ ràng và giảm tác động dây chuyền. Khi hợp đồng phản ánh nhu cầu ổn định của bên sử dụng, còn adapter giữ các chi tiết biến động, nhóm có thể thay đổi công nghệ và cách triển khai mà không làm lan rộng hiểu biết về những quyết định đó trong toàn hệ thống.
