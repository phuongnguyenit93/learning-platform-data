# Nhận diện việc áp dụng mẫu chỉ đổi hình thức mà vẫn giữ giả định ngầm

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt việc áp dụng đúng ý định của design pattern với việc chỉ thay đổi cấu trúc mã.
- Nhận diện giả định ngầm về trạng thái, thứ tự, vòng đời, lỗi, dữ liệu và quyền sở hữu còn tồn tại sau khi áp dụng mẫu.
- Phân tích vì sao Adapter, Strategy, Observer, Factory hoặc Composition vẫn có thể giữ coupling cao.
- Đặt giả định thành hợp đồng có thể quan sát và kiểm chứng.
- Dùng kịch bản thay đổi để đánh giá mẫu thiết kế có thực sự cô lập quyết định biến động hay không.

## 1. Mẫu thiết kế thay đổi cấu trúc, nhưng mục tiêu là thay đổi quan hệ phụ thuộc

Design pattern (mẫu thiết kế) cung cấp một cách tổ chức đối tượng và trách nhiệm để giải quyết một nhóm vấn đề thường gặp. Adapter có thể chuyển đổi giữa hai giao diện; Strategy cho phép thay đổi thuật toán; Observer tách publisher khỏi subscriber; Factory tập trung việc tạo đối tượng; Composition cho phép ghép hành vi từ các collaborator.

Tuy nhiên, **một cấu trúc trông giống mẫu thiết kế không tự động tạo ra loose coupling**. Nhóm có thể thay nhánh điều kiện bằng nhiều class Strategy, thay kế thừa bằng một đối tượng delegate hoặc bọc SDK trong một Adapter, nhưng các thành phần vẫn có thể phụ thuộc vào cùng giả định cũ:

- Mọi chiến lược đều phải dùng một biến global hoặc cùng trạng thái mutable.
- Caller phải gọi các phương thức theo một thứ tự không được công bố.
- Adapter vẫn để lộ mã lỗi, phân trang hoặc kiểu dữ liệu riêng của provider.
- Factory vẫn chọn lớp cụ thể bằng cấu hình hard-code ở nhiều nơi.
- Subscriber vẫn phụ thuộc vào thứ tự và thời điểm phát event dù không còn gọi trực tiếp publisher.

Trong các trường hợp đó, hình thức mã đã thay đổi nhưng quyền sở hữu quyết định và hợp đồng cộng tác chưa thay đổi. Coupling chỉ được chuyển sang một lớp trung gian hoặc một quy ước không chính thức.

Hãy đánh giá pattern bằng câu hỏi: **nếu một quyết định triển khai thay đổi, những thành phần nào còn phải biết hoặc phải sửa?** Nếu phạm vi ảnh hưởng vẫn rộng như trước, mẫu chưa tạo ra ranh giới mà hệ thống cần.

## 2. Phân biệt hình thức, ý định và kết quả thiết kế

Khi review một giải pháp có sử dụng pattern, cần nhìn ở ba mức:

| Mức đánh giá | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Hình thức | Mã có cấu trúc giống pattern nào? | Có interface PaymentStrategy và nhiều class triển khai. |
| Ý định | Pattern được dùng để tách quyết định nào? | Có thể thay thuật toán thanh toán mà không sửa use case. |
| Kết quả | Quyết định đó đã được cô lập thật chưa? | Use case không phụ thuộc SDK, trạng thái global hoặc thứ tự gọi riêng của từng provider. |

Chỉ nhận diện hình thức là chưa đủ. Hai thiết kế cùng dùng Strategy có thể có mức coupling rất khác nhau. Một thiết kế có nhiều class và interface nhưng mọi class vẫn đọc cùng biến global, trong khi một thiết kế đơn giản hơn có thể đã cô lập hoàn toàn phần thay đổi.

Pattern là công cụ để đạt một mục tiêu thiết kế. Nó không thay thế việc xác định:

- Ai sở hữu dữ liệu và quy tắc?
- Consumer cần khả năng nào?
- Hợp đồng bảo đảm hành vi gì?
- Quyết định nào có thể thay đổi độc lập?
- Thành phần nào chịu trách nhiệm chuyển đổi giữa hai mô hình?
- Khi lỗi xảy ra, ai xử lý và trạng thái có thể phục hồi ra sao?

## 3. Các loại giả định ngầm thường sống sót sau khi áp dụng pattern

Giả định ngầm là điều mà mã hoặc các thành phần cộng tác đang dựa vào nhưng hợp đồng không nói rõ. Một giả định có thể được giữ trong tên biến, thứ tự gọi, cấu hình mặc định, cách xử lý lỗi hoặc thói quen của người phát triển.

### 3.1. Giả định về trạng thái

Ví dụ:

- Một chiến lược giả định currentUser đã được thiết lập ở nơi khác.
- Adapter giả định request body chưa bị đọc hoặc tiêu thụ.
- Factory giả định cache toàn cục đã được khởi tạo.
- Subscriber giả định event luôn đến sau khi dữ liệu liên quan đã commit.

Nếu một thành phần phải biết trạng thái nội bộ do thành phần khác quản lý, ranh giới vẫn chưa rõ.

### 3.2. Giả định về thứ tự và thời điểm

Ví dụ:

- initialize() phải được gọi trước execute().
- Event OrderCreated luôn đến trước PaymentAuthorized.
- Adapter phải được cấu hình trước khi được resolve.
- Callback được giả định chạy đồng bộ ngay trong lời gọi publish().

Khi thứ tự là một phần của nghiệp vụ, nó cần được mô tả rõ. Nếu không, thay đổi scheduler, queue hoặc cách khởi tạo có thể làm hệ thống sai.

### 3.3. Giả định về dữ liệu và ngữ nghĩa

Ví dụ:

- Số tiền luôn dùng VND dù hợp đồng chỉ khai báo number.
- Ngày giờ luôn là UTC dù payload không chỉ rõ timezone.
- null và trường bị thiếu được xem là tương đương.
- Trang tiếp theo luôn có thể được tính bằng offset + limit.
- Mã trạng thái của provider được dùng như enum nghiệp vụ nội bộ.

Kiểu dữ liệu giống nhau không có nghĩa hai bên hiểu cùng một ý nghĩa. Adapter hoặc mapper phải chuyển đổi ngữ nghĩa, không chỉ đổi tên trường.

### 3.4. Giả định về lỗi và khả năng thử lại

Ví dụ:

- Mọi lỗi đều có thể retry.
- Timeout có nghĩa provider chưa thực hiện thao tác.
- Gửi lại một command không tạo tác dụng phụ trùng lặp.
- Subscriber lỗi thì publisher tự động thử lại.
- Adapter sẽ chuyển mọi lỗi SDK thành cùng một loại lỗi chung.

Các giả định này ảnh hưởng trực tiếp đến tính đúng đắn. Chúng cần được diễn đạt trong hợp đồng hoặc chính sách xử lý lỗi.

### 3.5. Giả định về vòng đời và quyền sở hữu

Ví dụ:

- Delegate luôn sống lâu như object đang giữ nó.
- Factory trả về instance mới mỗi lần gọi.
- Caller chịu trách nhiệm dispose một client do container tạo.
- Subscriber không còn được gọi sau khi hủy đăng ký.
- Một dependency scoped được phép giữ trong singleton.

Nếu quyền sở hữu không rõ, pattern có thể tạo thêm lớp nhưng vẫn giữ lỗi về lifecycle.

### 3.6. Giả định về concurrency và tính nhất quán

Ví dụ:

- Strategy được gọi tuần tự.
- Cache trong Adapter không bị nhiều request ghi đồng thời.
- Event handler hoàn thành trước khi event tiếp theo được xử lý.
- Dữ liệu đọc từ provider luôn mới nhất.
- Một instance có thể được dùng an toàn từ nhiều thread.

Hợp đồng cần nói rõ những bảo đảm mà consumer có thể dựa vào, hoặc giới hạn cách sử dụng nếu implementation không hỗ trợ concurrency.

## 4. Ví dụ 1: đổi điều kiện thành Strategy nhưng vẫn dùng trạng thái ẩn

Giả sử một ứng dụng tính phí giao hàng theo khu vực. Ban đầu, logic nằm trong một nhánh điều kiện:

~~~ts
function calculateDeliveryFee(zone: string, weight: number): number {
  if (zone === "urban") return weight * 1200;
  if (zone === "suburban") return weight * 1800;
  return weight * 2500;
}
~~~

Nhóm chuyển sang Strategy:

~~~ts
interface DeliveryFeeStrategy {
  calculate(weight: number): number;
}

class UrbanFeeStrategy implements DeliveryFeeStrategy {
  calculate(weight: number): number {
    return weight * globalPricing.currentUrbanRate;
  }
}

class SuburbanFeeStrategy implements DeliveryFeeStrategy {
  calculate(weight: number): number {
    return weight * globalPricing.currentSuburbanRate;
  }
}
~~~

Cấu trúc đã có interface và các implementation riêng. Tuy nhiên, mỗi strategy vẫn đọc một biến global globalPricing. Giả định ngầm còn lại là cấu hình đã được tải, không thay đổi giữa phép tính và luôn thuộc đúng tenant hoặc request hiện tại.

Khi nhiều request của các tenant khác nhau chạy đồng thời, một lần cập nhật global pricing có thể ảnh hưởng đến phép tính đang diễn ra. Strategy đã tách thuật toán nhưng chưa tách nguồn dữ liệu và quyền sở hữu cấu hình.

### 4.1. Làm rõ hợp đồng và truyền dữ liệu cần thiết

~~~ts
type DeliveryContext = {
  weightGrams: number;
  ratePerKilogram: bigint;
  currency: string;
};

interface DeliveryFeeStrategy {
  calculate(context: DeliveryContext): Money;
}

class UrbanFeeStrategy implements DeliveryFeeStrategy {
  calculate(context: DeliveryContext): Money {
    const feeMinorUnits =
      BigInt(context.weightGrams) * context.ratePerKilogram / 1000n;
    return Money.create(feeMinorUnits, context.currency);
  }
}

class DeliveryFeeService {
  constructor(private readonly strategy: DeliveryFeeStrategy) {}

  calculate(context: DeliveryContext): Money {
    return this.strategy.calculate(context);
  }
}
~~~

Trong thiết kế này, nguồn cấu hình thuộc về thành phần chuẩn bị DeliveryContext. Strategy nhận dữ liệu rõ ràng qua hợp đồng. Ví dụ dùng số nguyên để minh họa đơn vị và tránh phép tính tiền bằng floating point; hệ thống thực tế cần định nghĩa quy tắc làm tròn và đơn vị tiền cụ thể.

Strategy vẫn có thể cần collaborator riêng để đọc chính sách, nhưng khi đó hợp đồng phải xác định cách đọc, phạm vi tenant, thời điểm hiệu lực và yêu cầu nhất quán. Không nên để strategy âm thầm lấy trạng thái từ nơi khác.

## 5. Ví dụ 2: Adapter chỉ bọc API mà không chuyển đổi hợp đồng

Giả sử hệ thống dùng dịch vụ lưu trữ tệp bên ngoài. Adapter được tạo để che giấu SDK:

~~~ts
interface FileStorage {
  upload(file: ProviderFile): Promise<ProviderUploadResult>;
}

class StorageAdapter implements FileStorage {
  constructor(private readonly sdk: VendorStorageSdk) {}

  upload(file: ProviderFile): Promise<ProviderUploadResult> {
    return this.sdk.upload(file);
  }
}
~~~

Lớp có tên Adapter, nhưng chữ ký vẫn dùng ProviderFile và ProviderUploadResult. Consumer vẫn phải biết cấu trúc SDK, mã lỗi, quy tắc tên bucket và cách provider biểu diễn kết quả. Nếu đổi nhà cung cấp, consumer có thể phải sửa hàng loạt.

Đây là một wrapper chuyển tiếp, chưa phải ranh giới chống lại thay đổi.

### 5.1. Adapter cần chuyển đổi cả dữ liệu lẫn ngữ nghĩa

~~~ts
type UploadDocument = {
  documentId: string;
  content: Uint8Array;
  mediaType: string;
};

type StoredDocument = {
  documentId: string;
  storageReference: string;
};

interface DocumentStore {
  save(document: UploadDocument): Promise<StoredDocument>;
}

class VendorDocumentStore implements DocumentStore {
  constructor(
    private readonly sdk: VendorStorageSdk,
    private readonly bucket: string,
  ) {}

  async save(document: UploadDocument): Promise<StoredDocument> {
    try {
      const result = await this.sdk.upload({
        bucket: this.bucket,
        key: document.documentId,
        body: document.content,
        contentType: document.mediaType,
      });

      return {
        documentId: document.documentId,
        storageReference: result.objectUrl,
      };
    } catch (error) {
      throw mapStorageError(error);
    }
  }
}
~~~

Consumer làm việc với DocumentStore và các kiểu dữ liệu do ứng dụng sở hữu. Adapter chuyển đổi request, response và lỗi của provider. Khi provider đổi tên trường hoặc cấu trúc SDK, thay đổi có thể được giữ trong adapter nếu ngữ nghĩa công khai vẫn được bảo đảm.

Adapter vẫn cần xác định rõ timeout, retry, tính idempotent và thời điểm upload được xem là hoàn tất. Nếu những khác biệt đó ảnh hưởng đến consumer, chúng phải được thể hiện trong hợp đồng.

## 6. Ví dụ 3: thay kế thừa bằng composition nhưng chuyển giả định sang delegate

Composition thường được dùng để giảm phụ thuộc vào lớp cha. Nhưng nếu consumer vẫn phải gọi collaborator theo một thứ tự ngầm, coupling chỉ chuyển từ hierarchy sang object graph.

Ví dụ:

~~~ts
interface ReportWriter {
  initialize(): void;
  write(row: ReportRow): void;
  finish(): string;
}

class ReportExporter {
  constructor(private readonly writer: ReportWriter) {}

  export(rows: readonly ReportRow[]): string {
    this.writer.initialize();
    for (const row of rows) {
      this.writer.write(row);
    }
    return this.writer.finish();
  }
}
~~~

Consumer phải biết chuỗi initialize(), nhiều lần write() rồi finish(). Nếu gọi write() trước initialize(), hoặc gọi finish() hai lần, implementation có thể lỗi. Hợp đồng không thể hiện state machine và trách nhiệm kết thúc phiên làm việc.

### 6.1. Đưa trình tự vào nơi sở hữu quy trình

~~~ts
interface ReportEncoder {
  encode(rows: readonly ReportRow[]): Promise<Uint8Array>;
}

class ReportExporter {
  constructor(private readonly encoder: ReportEncoder) {}

  async export(rows: readonly ReportRow[]): Promise<Uint8Array> {
    return this.encoder.encode(rows);
  }
}
~~~

Nếu encoder cần khởi tạo stream, ghi từng dòng và đóng tài nguyên, nó tự sở hữu chuỗi bước đó bên trong encode(). Consumer chỉ thấy một thao tác hoàn chỉnh với kết quả rõ ràng. Nếu dữ liệu quá lớn để giữ trong bộ nhớ, hợp đồng có thể dùng một abstraction stream hoặc sink với quy tắc backpressure và disposal được định nghĩa rõ.

Không phải lúc nào cũng cần gom thành một phương thức. Nếu consumer thực sự phải điều khiển một phiên làm việc nhiều bước, hãy biểu diễn lifecycle bằng kiểu riêng và trạng thái hợp lệ, hoặc cung cấp callback/context đảm bảo cleanup.

## 7. Ví dụ 4: Observer tách lời gọi trực tiếp nhưng vẫn phụ thuộc thứ tự event

Observer cho phép publisher phát thông báo đến subscriber mà không cần biết từng subscriber cụ thể. Tuy nhiên, subscriber có thể vẫn phụ thuộc vào các giả định ngầm:

- Event được giao đồng bộ hay bất đồng bộ?
- Thứ tự event có được bảo đảm không?
- Event có thể được giao nhiều lần không?
- Subscriber lỗi có làm publisher thất bại không?
- Dữ liệu trong event là snapshot hay chỉ là ID để truy vấn lại?
- Event được phát trước hay sau khi transaction commit?

Ví dụ, một subscriber nhận OrderCreated rồi đọc payment record với giả định payment đã được tạo. Nếu publisher phát event trước khi transaction chứa payment commit, subscriber có thể không tìm thấy dữ liệu.

Chỉ chuyển từ lời gọi orderService.notify() sang eventBus.publish() chưa giải quyết được vấn đề. Hợp đồng event cần xác định thời điểm phát và ý nghĩa dữ liệu. Với sự kiện cần phản ánh trạng thái đã commit, có thể dùng transactional outbox để ghi event cùng transaction nghiệp vụ rồi phát sau.

Nếu message có thể được giao nhiều lần, subscriber cần xử lý idempotent hoặc deduplicate. Nếu thứ tự quan trọng, cần xác định ordering key và phạm vi bảo đảm của broker. Những điều này là một phần của hợp đồng cộng tác, không phải chi tiết có thể bỏ qua vì đã dùng Observer hoặc event bus.

## 8. Ví dụ 5: Factory che giấu new nhưng vẫn hard-code quyết định

Factory có thể tập trung việc tạo đối tượng:

~~~ts
class PaymentGatewayFactory {
  create(): PaymentGateway {
    return new AcmePaymentGateway(process.env.PAYMENT_API_KEY!);
  }
}
~~~

Consumer không gọi new AcmePaymentGateway() trực tiếp, nhưng factory vẫn hard-code provider và đọc cấu hình global. Nếu cần chạy test, đổi provider theo tenant hoặc dùng sandbox, factory có thể trở thành nơi chứa nhiều giả định và nhánh điều kiện.

Một thiết kế rõ hơn là để composition root chọn implementation và cung cấp dependency:

~~~ts
interface PaymentGateway {
  authorize(request: PaymentRequest): Promise<Authorization>;
}

class CheckoutService {
  constructor(private readonly gateway: PaymentGateway) {}
}

// Composition root:
const gateway = configuration.paymentProvider === "acme"
  ? new AcmePaymentGateway(configuration.acmeCredentials)
  : new ContosoPaymentGateway(configuration.contosoCredentials);

const checkout = new CheckoutService(gateway);
~~~

Ví dụ minh họa điểm lắp ghép. Trong ứng dụng thực tế, nên dùng cấu hình đã được xác thực và factory/DI container phù hợp. Nếu lựa chọn provider theo tenant hoặc request, cần truyền context rõ ràng và xác định cách quản lý credential, lifetime, cache và concurrency.

Factory có ích khi nó đóng gói một quy trình tạo phức tạp hoặc bảo vệ invariant khởi tạo. Nếu nó chỉ chuyển lời gọi new mà vẫn giữ lựa chọn triển khai rải rác hoặc global state, lợi ích về coupling còn hạn chế.

## 9. Dấu hiệu pattern chỉ đổi hình thức

Khi review một giải pháp, hãy tìm những dấu hiệu sau:

| Dấu hiệu | Giả định còn tồn tại | Câu hỏi kiểm tra |
| --- | --- | --- |
| Interface mới nhưng chữ ký dùng kiểu của SDK | Consumer vẫn phụ thuộc mô hình provider. | Có thể thay kiểu bằng dữ liệu do consumer sở hữu không? |
| Nhiều Strategy cùng đọc global state | Trạng thái và cấu hình không có chủ sở hữu rõ. | Dữ liệu cần thiết có thể được truyền qua context hoặc collaborator không? |
| Adapter chỉ chuyển tiếp lời gọi | Ngữ nghĩa và lỗi provider bị lộ ra ngoài. | Adapter có chuyển đổi dữ liệu, lỗi và cam kết không? |
| Composition yêu cầu gọi nhiều bước theo thứ tự | Lifecycle vẫn là quy ước ngầm. | Có thể cung cấp một thao tác hoàn chỉnh hoặc stateful contract rõ ràng không? |
| Observer không định nghĩa ordering/delivery | Subscriber dựa vào thời điểm và số lần giao event. | Event có thể trễ, lặp hoặc đến sai thứ tự không? |
| Factory chọn implementation bằng global config | Quyết định triển khai vẫn bị ẩn và khó thay thế. | Ai sở hữu lựa chọn và cấu hình được truyền từ đâu? |
| Mock test chỉ xác minh lời gọi nội bộ | Test khóa vào cấu trúc thay vì hành vi. | Consumer có thể được kiểm thử qua kết quả hợp đồng không? |
| Mọi implementation có cùng chữ ký nhưng khác ngữ nghĩa | Hợp đồng chỉ thống nhất cú pháp. | Các implementation có cùng bảo đảm, lỗi và tác dụng phụ không? |

Một dấu hiệu riêng lẻ chưa chứng minh thiết kế sai. Nó chỉ ra nơi cần đặt câu hỏi về quyền sở hữu, hợp đồng và phạm vi thay đổi.

## 10. Cách phát hiện giả định ngầm có hệ thống

### 10.1. Theo dõi một kịch bản thay đổi

Chọn một thay đổi thực tế, chẳng hạn:

- Đổi nhà cung cấp lưu trữ.
- Thêm một chiến lược định giá.
- Chuyển event bus từ giao đồng bộ sang giao bất đồng bộ.
- Thay cấu trúc dữ liệu nội bộ.
- Chạy nhiều instance thay vì một process.
- Xử lý lại message sau timeout.

Sau đó theo dõi:

1. File hoặc module nào phải sửa?
2. Consumer nào phải biết tên implementation mới?
3. Có cấu hình global hoặc trạng thái dùng chung nào cần thay?
4. Test nào bị sửa chỉ vì cấu trúc nội bộ thay đổi?
5. Có giả định về thứ tự, lifecycle hoặc lỗi nào phải truyền sang consumer?

Nếu một thay đổi triển khai buộc nhiều consumer sửa dù hợp đồng nghiệp vụ không đổi, abstraction có thể chưa cô lập đúng quyết định.

### 10.2. Hỏi “điều gì phải luôn đúng?”

Với mỗi ranh giới, ghi lại các invariant và cam kết:

- Đầu vào nào hợp lệ?
- Kết quả được xem là hoàn tất khi nào?
- Dữ liệu có thể thay đổi trong lúc sử dụng không?
- Có bảo đảm thứ tự hay không?
- Lỗi nào có thể retry?
- Ai sở hữu và giải phóng tài nguyên?
- Có thể gọi đồng thời không?
- Consumer có được phép lưu cache hoặc giữ tham chiếu không?

Điều không được ghi thành hợp đồng thường trở thành giả định của một implementation cụ thể.

### 10.3. Tách yêu cầu nghiệp vụ khỏi quy ước triển khai

Ví dụ, yêu cầu nghiệp vụ có thể là “mỗi hóa đơn đã phát hành phải có một bản lưu trữ truy xuất được”. Các quy ước triển khai có thể là:

- Lưu JSON.
- Đặt object key theo năm/tháng.
- Dùng bucket của nhà cung cấp X.
- Retry ba lần.

Hợp đồng consumer cần thể hiện khả năng lưu và truy xuất hóa đơn cùng ngữ nghĩa bền vững cần thiết. Adapter có thể sở hữu JSON, bucket và object key. Retry chỉ cần được đưa ra hợp đồng nếu nó ảnh hưởng đến thời gian, kết quả hoặc lỗi mà consumer quan sát được.

### 10.4. Kiểm tra đồ thị phụ thuộc thực tế

Vẽ các module và hướng import, rồi thêm những phụ thuộc không thể hiện qua import:

- Global state và environment variables.
- Shared database tables.
- Event ordering và message schema.
- Cache keys và invalidation rules.
- Lifecycle và disposal.
- Cấu hình runtime và feature flags.

Một sơ đồ chỉ có interface và class có thể bỏ sót các phụ thuộc dữ liệu, thời gian và vận hành. Hãy bổ sung chúng để thấy ranh giới thực tế.

## 11. Chuyển giả định ngầm thành hợp đồng có thể kiểm chứng

Sau khi nhận diện giả định, không nhất thiết phải tạo thêm interface. Hãy chọn cách thể hiện phù hợp:

| Giả định | Cách làm rõ |
| --- | --- |
| Đơn vị tiền tệ | Value object hoặc kiểu Money gồm amount và currency. |
| Thứ tự event | Ghi rõ ordering key và phạm vi ordering trong hợp đồng message. |
| Event có thể giao lặp | Định nghĩa event ID và yêu cầu consumer xử lý idempotent. |
| Thao tác đã hoàn tất | Nêu rõ thời điểm commit hoặc trạng thái accepted/completed. |
| Một phiên làm việc cần đóng | Dùng using, close() hoặc scope có quyền sở hữu rõ ràng. |
| Provider có lỗi riêng | Adapter ánh xạ sang nhóm lỗi ổn định theo nhu cầu consumer. |
| Nhiều request cùng truy cập | Xác định thread-safety, synchronization hoặc quyền sở hữu single-writer. |
| Dữ liệu có thể cũ | Công bố consistency/freshness hoặc timestamp/version. |

Hợp đồng không cần mô tả mọi chi tiết. Nó cần mô tả những điều consumer phải biết để sử dụng đúng và những điều provider phải bảo đảm để có thể thay thế implementation.

## 12. Kiểm thử để phân biệt hành vi với chi tiết nội bộ

### 12.1. Consumer test

Kiểm thử consumer qua public contract hoặc port. Dùng fake để cung cấp kết quả và lỗi có ý nghĩa, rồi xác minh hành vi consumer. Tránh yêu cầu test biết class cụ thể hoặc thứ tự gọi private helper nếu đó không phải cam kết.

### 12.2. Contract test cho nhiều implementation

Nếu nhiều Strategy, Adapter hoặc provider cùng hiện thực một hợp đồng, chạy chung bộ contract test trên từng implementation. Bộ test nên kiểm tra:

- Kết quả với đầu vào đại diện và trường hợp biên.
- Quy tắc lỗi và khả năng retry.
- Đơn vị, timezone, nullability và quy tắc sắp xếp.
- Tính idempotent hoặc ordering nếu hợp đồng yêu cầu.
- Hành vi khi dữ liệu rỗng, provider timeout hoặc tài nguyên không sẵn sàng.

### 12.3. Integration test tại ranh giới ngoài

Fake không chứng minh SDK hoặc broker thật hoạt động đúng. Dùng integration test để kiểm tra serialization, xác thực, transaction, retry, event delivery hoặc resource lifecycle với hệ thống thực tế hay môi trường tương thích.

### 12.4. Change-oriented test

Viết một kiểm thử hoặc thử nghiệm thay thế implementation. Ví dụ, chạy cùng test của DocumentStore với adapter của hai provider. Nếu consumer phải đổi test chỉ vì provider thay đổi tên field nội bộ, có thể kiểu dữ liệu của provider đã lọt qua ranh giới.

Không cần mock mọi collaborator. Mock quá sâu có thể tái tạo chính cấu trúc nội bộ mà ta muốn giữ tự do thay đổi. Hãy ưu tiên kiểm tra kết quả và cam kết quan sát được.

## 13. Quy trình review một pattern trước khi chấp nhận

1. **Nêu vấn đề ban đầu:** quyết định hoặc phụ thuộc nào đang gây tác động dây chuyền?
2. **Nêu mục tiêu của pattern:** pattern được chọn để cô lập phần nào?
3. **Xác định consumer và owner:** ai sử dụng capability, ai sở hữu dữ liệu và quy tắc?
4. **Liệt kê giả định ngầm:** trạng thái, thứ tự, lỗi, lifecycle, concurrency và ngữ nghĩa dữ liệu.
5. **Kiểm tra hợp đồng:** các giả định quan trọng đã được biểu diễn rõ chưa?
6. **Thử kịch bản thay đổi:** thay provider, thuật toán hoặc cách giao event và ghi lại phạm vi sửa.
7. **Kiểm tra khả năng thay thế:** implementation khác có thực hiện cùng ngữ nghĩa không?
8. **Chọn mức abstraction:** giữ pattern, thu hẹp interface, thêm adapter, dùng composition hoặc đơn giản hóa nếu cấu trúc hiện tại đã đủ.
9. **Kiểm thử hai phía:** kiểm thử consumer theo hợp đồng và adapter/implementation ở ranh giới.
10. **Đánh giá chi phí:** số lớp, interface và cấu hình mới có tạo lợi ích rõ so với chi phí bảo trì không?

## 14. Những sai lầm thường gặp

**Đếm số pattern để đánh giá chất lượng.** Nhiều pattern không đồng nghĩa với coupling thấp. Hãy đánh giá phạm vi ảnh hưởng khi một quyết định thay đổi.

**Đổi tên wrapper thành Adapter.** Nếu kiểu dữ liệu, lỗi và ngữ nghĩa của provider vẫn đi qua, wrapper chưa bảo vệ consumer.

**Tạo interface nhưng vẫn dùng global state.** Hình thức phụ thuộc đảo ngược đã xuất hiện, nhưng dữ liệu và cấu hình vẫn có thể tạo coupling ẩn.

**Chuyển inheritance sang composition mà giữ lifecycle ngầm.** Consumer vẫn phải gọi đúng thứ tự hoặc giữ trạng thái delegate. Hãy định nghĩa lifecycle hoặc đóng gói chuỗi thao tác.

**Dùng event để tránh lời gọi trực tiếp nhưng bỏ qua delivery semantics.** Subscriber vẫn có thể phụ thuộc vào ordering, duplicate và transaction timing.

**Dùng Factory để che giấu lựa chọn hard-code.** Tập trung việc tạo đối tượng không có ích nếu quyết định provider vẫn nằm trong global config hoặc rải rác.

**Viết test theo sơ đồ class.** Test sẽ hỏng khi refactor dù hành vi không đổi. Kiểm thử hợp đồng và kết quả quan sát được.

**Tạo abstraction cho mọi giả định.** Không phải giả định nào cũng cần interface mới. Có thể chỉ cần kiểu dữ liệu rõ, tài liệu hợp đồng, invariant hoặc một quy tắc lifecycle.

## 15. Checklist review

- Pattern được chọn để giải quyết vấn đề phụ thuộc cụ thể nào?
- Consumer có còn phải biết implementation hoặc SDK cụ thể không?
- Dữ liệu và cấu hình có đi qua global state hoặc biến môi trường ẩn không?
- Thứ tự gọi, thời điểm event và lifecycle có được định nghĩa rõ không?
- Đơn vị, timezone, nullability và schema có cùng ngữ nghĩa ở hai phía không?
- Lỗi, timeout, retry và idempotency có được thể hiện trong hợp đồng khi cần không?
- Implementation có an toàn với concurrency trong phạm vi sử dụng không?
- Adapter có chuyển đổi ngữ nghĩa hay chỉ chuyển tiếp lời gọi?
- Factory có sở hữu quyết định tạo và cấu hình ở một điểm rõ ràng không?
- Các implementation thay thế có vượt qua cùng contract test không?
- Một kịch bản thay đổi có giới hạn phạm vi sửa như mục tiêu ban đầu không?
- Cấu trúc pattern mới có mang lại lợi ích lớn hơn chi phí duy trì không?

Áp dụng design pattern có ý nghĩa khi nó làm rõ trách nhiệm, hợp đồng và hướng phụ thuộc. Nếu chỉ thay hình thức mã mà vẫn giữ global state, thứ tự gọi, kiểu dữ liệu provider hoặc giả định lifecycle không được công bố, coupling vẫn còn nguyên. Hãy kiểm tra thiết kế bằng một kịch bản thay đổi cụ thể, làm rõ những giả định mà consumer phải dựa vào và kiểm thử các cam kết quan sát được. Khi đó, pattern mới thực sự giúp giới hạn tác động của thay đổi.
