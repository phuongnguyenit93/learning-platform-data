# Phân tách giao diện theo nhóm nhu cầu sử dụng

Một giao diện là hợp đồng mà thành phần cung cấp cho bên sử dụng. Khi một giao diện chứa quá nhiều thao tác không liên quan, mỗi bên gọi có thể phải phụ thuộc vào một tập phương thức lớn dù chỉ cần một phần nhỏ. Khi hợp đồng thay đổi, những bên không sử dụng chức năng mới vẫn có thể phải sửa mã, biên dịch lại hoặc kiểm thử lại.

Nguyên tắc phân tách giao diện (Interface Segregation Principle – ISP) khuyến nghị thiết kế các giao diện nhỏ theo nhu cầu thực tế của client. Một client chỉ nên phụ thuộc vào những thao tác mà nó cần để hoàn thành trách nhiệm. Cách tổ chức này giúp giảm liên kết, làm rõ quyền sử dụng và giới hạn tác động khi hợp đồng thay đổi.

Tuy nhiên, phân tách giao diện không có nghĩa là tạo một interface cho từng phương thức. Các thao tác có cùng mục đích, cùng nhóm người sử dụng và thường thay đổi cùng nhau nên được giữ trong một hợp đồng gắn kết. Bài học này trình bày cách nhận diện nhóm nhu cầu, tách hợp đồng đúng mức, kết hợp nhiều khả năng khi cần và kiểm thử các ranh giới sau khi phân tách.

## 1. Hiểu nguyên tắc phân tách giao diện

### 1.1. Giao diện lớn tạo ra phụ thuộc không cần thiết

Giả sử hệ thống bán hàng có một giao diện chung để quản lý sản phẩm, tồn kho, đơn hàng và thanh toán:

~~~ts
interface CommerceService {
  findProduct(sku: string): Promise<Product>;
  updateProduct(product: Product): Promise<void>;
  reserveStock(sku: string, quantity: number): Promise<string>;
  releaseStock(reservationId: string): Promise<void>;
  createOrder(input: OrderInput): Promise<Order>;
  cancelOrder(orderId: string): Promise<void>;
  authorizePayment(orderId: string): Promise<PaymentResult>;
  refundPayment(paymentId: string): Promise<void>;
}
~~~

Một màn hình tra cứu sản phẩm chỉ cần đọc thông tin sản phẩm. Nhưng nếu nó nhận một đối tượng kiểu CommerceService, hợp đồng mà nó nhìn thấy còn chứa các thao tác sửa sản phẩm, giữ hàng, hủy đơn và hoàn tiền.

Điều này tạo ra một số vấn đề:

- Client phụ thuộc vào nhiều khái niệm không liên quan đến trách nhiệm của nó.
- Một thay đổi trong hợp đồng lớn có thể ảnh hưởng đến nhiều client.
- Implementation giả dùng trong kiểm thử phải triển khai nhiều phương thức không cần thiết.
- Quyền sử dụng khó giới hạn: một client chỉ cần đọc lại được cấp khả năng ghi hoặc thao tác nghiệp vụ khác.
- Interface trở thành nơi tập hợp chức năng theo kỹ thuật hoặc theo một lớp triển khai thay vì theo nhu cầu sử dụng.

### 1.2. Định nghĩa ISP

ISP phát biểu rằng **client không nên bị buộc phụ thuộc vào những phương thức mà nó không sử dụng**.

Trong thiết kế, điều này thường có nghĩa:

1. Xác định mỗi client cần khả năng nào để hoàn thành nhiệm vụ.
2. Nhóm các thao tác liên quan thành hợp đồng nhỏ, có ý nghĩa.
3. Cho client phụ thuộc vào hợp đồng phù hợp với nhu cầu đó.
4. Giữ implementation chịu trách nhiệm thực hiện các hợp đồng mà nó hỗ trợ.
5. Kết hợp nhiều hợp đồng ở nơi một client thực sự cần nhiều khả năng.

Mục tiêu là giảm phụ thuộc không cần thiết giữa client và provider, đồng thời giữ cho mỗi hợp đồng có sự gắn kết nội tại.

### 1.3. Phân tách theo client và vai trò

Một client là thành phần sử dụng giao diện. Client có thể là:

- Một use case hoặc application service.
- Một module nghiệp vụ.
- Một màn hình hoặc API handler.
- Một worker xử lý message.
- Một adapter tích hợp với hệ thống ngoài.
- Một tác vụ nền hoặc báo cáo.

Hai client cùng gọi một provider có thể có nhu cầu rất khác nhau. Ví dụ, màn hình tra cứu cần đọc sản phẩm; tiến trình cập nhật danh mục cần sửa thông tin sản phẩm; quy trình đặt hàng cần kiểm tra và giữ tồn kho. Không nhất thiết cả ba phải phụ thuộc vào cùng một giao diện lớn.

## 2. Nhận diện nhóm nhu cầu sử dụng

### 2.1. Bắt đầu từ hành vi client thực sự gọi

Đừng bắt đầu bằng cách chia interface theo số lượng phương thức hoặc theo từng lớp hiện có. Hãy lập danh sách client và những hành vi mà mỗi client sử dụng.

Ví dụ:

| Client | Nhu cầu | Thao tác cần dùng |
|---|---|---|
| ProductSearch | Hiển thị thông tin sản phẩm | Tìm sản phẩm theo SKU |
| ProductAdmin | Cập nhật danh mục | Tìm và cập nhật sản phẩm |
| PlaceOrder | Tạo đơn và giữ hàng | Kiểm tra khả năng giữ, tạo reservation |
| CancelOrder | Hủy đơn | Giải phóng reservation |
| PaymentWorkflow | Xử lý thanh toán | Ủy quyền và hoàn tiền |
| SalesReport | Tổng hợp doanh số | Đọc dữ liệu đơn hàng đã hoàn tất |

Bảng này cho thấy những nhóm nhu cầu tự nhiên: đọc danh mục, quản trị danh mục, quản lý reservation, xử lý thanh toán và đọc dữ liệu báo cáo.

### 2.2. Nhóm thao tác có cùng mục đích

Một nhóm thao tác nên có ý nghĩa đối với client và provider. Có thể xem xét:

- Các thao tác cùng phục vụ một mục tiêu nghiệp vụ.
- Các thao tác thường được một nhóm client sử dụng cùng nhau.
- Các thao tác có cùng quyền truy cập hoặc cùng điều kiện bảo mật.
- Các thao tác có cùng vòng đời và thường thay đổi cùng nhau.
- Các thao tác có cùng ngữ nghĩa lỗi và yêu cầu nhất quán.

Ví dụ, đọc sản phẩm và cập nhật sản phẩm đều liên quan đến danh mục, nhưng quyền và nhóm client khác nhau. Có thể tách ProductReader và ProductEditor. Ngược lại, tìm sản phẩm theo SKU và tìm theo tên có thể cùng thuộc ProductReader nếu cả hai phục vụ nhu cầu đọc danh mục.

### 2.3. Không nhầm giao diện nhỏ với giao diện gắn kết

Một interface chỉ có một phương thức không tự động là thiết kế tốt. Nếu nhiều phương thức cùng phục vụ một khả năng ổn định, việc tách chúng thành nhiều interface riêng có thể khiến client phải khai báo nhiều phụ thuộc và làm hợp đồng khó hiểu hơn.

Hãy đánh giá theo câu hỏi:

- Client nào cần nhóm thao tác này?
- Các thao tác có cùng mục tiêu nghiệp vụ không?
- Chúng có cùng lý do thay đổi không?
- Có client nào phải phụ thuộc vào thao tác mà nó không thể hoặc không nên gọi không?
- Việc tách có làm hợp đồng rõ hơn và giảm thay đổi lan rộng không?

Một giao diện nhỏ nhưng không có ý nghĩa nghiệp vụ, chỉ phản ánh cách tổ chức mã nguồn, có thể làm tăng số lượng khái niệm mà nhóm phải duy trì.

## 3. Refactor từ giao diện lớn sang các hợp đồng theo nhu cầu

### 3.1. Giao diện ban đầu

Giả sử một hệ thống có giao diện quản lý thiết bị văn phòng:

~~~ts
type DocumentFile = { content: Uint8Array };
type ScanFile = { content: Uint8Array };

interface OfficeDevice {
  print(document: DocumentFile): Promise<void>;
  scan(): Promise<ScanFile>;
  fax(number: string, document: DocumentFile): Promise<void>;
  staple(copies: number): Promise<void>;
}
~~~

Một máy in đơn giản chỉ hỗ trợ in. Một máy quét chỉ hỗ trợ scan. Một thiết bị đa chức năng hỗ trợ cả in, scan và fax.

Nếu client chỉ cần in nhưng nhận OfficeDevice, nó bị phụ thuộc vào scan, fax và staple. Implementation của máy in đơn giản cũng có thể phải cung cấp phương thức không được hỗ trợ hoặc ném lỗi khi các phương thức đó được gọi.

Ví dụ sau là dấu hiệu của một hợp đồng không phù hợp:

~~~ts
class BasicPrinter implements OfficeDevice {
  async print(document: DocumentFile): Promise<void> {
    // Gửi tài liệu tới máy in.
  }

  async scan(): Promise<ScanFile> {
    throw new Error("Scanning is not supported");
  }

  async fax(number: string, document: DocumentFile): Promise<void> {
    throw new Error("Fax is not supported");
  }

  async staple(copies: number): Promise<void> {
    throw new Error("Stapling is not supported");
  }
}
~~~

Các phương thức ném lỗi không phải lúc nào cũng sai, nhưng nếu implementation thường xuyên phải báo không hỗ trợ một phần hợp đồng, đó là dấu hiệu cần xem xét lại cách phân nhóm khả năng.

### 3.2. Tách theo khả năng

Có thể phân tách giao diện thành các hợp đồng:

~~~ts
interface Printer {
  print(document: DocumentFile): Promise<void>;
}

interface Scanner {
  scan(): Promise<ScanFile>;
}

interface Fax {
  sendFax(number: string, document: DocumentFile): Promise<void>;
}

interface Stapler {
  staple(copies: number): Promise<void>;
}
~~~

Implementation chỉ cần khai báo khả năng mà nó thực sự hỗ trợ:

~~~ts
class BasicPrinter implements Printer {
  async print(document: DocumentFile): Promise<void> {
    // Gửi tài liệu tới máy in.
  }
}

class MultiFunctionDevice
  implements Printer, Scanner, Fax {
  async print(document: DocumentFile): Promise<void> {
    // In tài liệu.
  }

  async scan(): Promise<ScanFile> {
    // Quét tài liệu.
    return { content: new Uint8Array() };
  }

  async sendFax(
    number: string,
    document: DocumentFile,
  ): Promise<void> {
    // Gửi fax.
  }
}
~~~

Client in tài liệu chỉ phụ thuộc vào Printer:

~~~ts
class PrintJob {
  constructor(private readonly printer: Printer) {}

  async execute(document: DocumentFile): Promise<void> {
    await this.printer.print(document);
  }
}
~~~

Client quét tài liệu chỉ phụ thuộc vào Scanner. Thiết bị đa chức năng có thể thực hiện nhiều interface, nhưng từng client chỉ nhận khả năng mà nó cần.

### 3.3. Kết hợp các giao diện tại client cần nhiều khả năng

Một quy trình có thể cần nhiều khả năng. Khi đó, client có thể nhận nhiều phụ thuộc riêng:

~~~ts
class CopyJob {
  constructor(
    private readonly scanner: Scanner,
    private readonly printer: Printer,
  ) {}

  async execute(): Promise<void> {
    const document = await this.scanner.scan();
    await this.printer.print({
      content: document.content,
    });
  }
}
~~~

Client CopyJob cần cả scan và print nên phụ thuộc vào cả hai hợp đồng. Client PrintJob không cần biết Scanner tồn tại.

Nếu một thiết bị đa chức năng triển khai cả hai interface, nơi lắp ghép có thể truyền cùng một đối tượng vào hai tham số. Việc tách interface không yêu cầu tạo nhiều đối tượng vật lý hoặc nhiều service khác nhau.

## 4. Ví dụ trong hệ thống bán hàng

### 4.1. Tách theo nhóm client

Một interface CatalogService lớn có thể phục vụ nhiều nhu cầu:

~~~ts
interface CatalogService {
  findBySku(sku: string): Promise<Product | null>;
  search(query: string): Promise<Product[]>;
  create(product: Product): Promise<void>;
  update(product: Product): Promise<void>;
  archive(sku: string): Promise<void>;
  exportCsv(): Promise<Uint8Array>;
}
~~~

Nhưng các client có nhu cầu khác nhau:

- Màn hình tìm kiếm chỉ đọc.
- Công cụ quản trị cần tạo, sửa và lưu trữ sản phẩm.
- Tác vụ xuất dữ liệu cần đọc danh mục theo cách phù hợp với báo cáo.

Có thể tách thành các hợp đồng:

~~~ts
interface ProductReader {
  findBySku(sku: string): Promise<Product | null>;
  search(query: string): Promise<Product[]>;
}

interface ProductWriter {
  create(product: Product): Promise<void>;
  update(product: Product): Promise<void>;
  archive(sku: string): Promise<void>;
}

interface ProductExporter {
  exportCsv(): Promise<Uint8Array>;
}
~~~

Khi đó, mỗi client chỉ nhận nhóm thao tác phù hợp:

~~~ts
class ProductSearch {
  constructor(private readonly products: ProductReader) {}

  async execute(query: string): Promise<Product[]> {
    return this.products.search(query);
  }
}

class ProductAdministration {
  constructor(private readonly products: ProductWriter) {}

  async rename(product: Product, newName: string): Promise<void> {
    await this.products.update({ ...product, name: newName });
  }
}

class CatalogExportJob {
  constructor(private readonly exporter: ProductExporter) {}

  async execute(): Promise<Uint8Array> {
    return this.exporter.exportCsv();
  }
}
~~~

ProductSearch không phụ thuộc vào khả năng ghi. ProductAdministration không cần biết cách xuất CSV. CatalogExportJob không cần quyền cập nhật danh mục.

### 4.2. Một implementation có thể cung cấp nhiều interface

Nếu cùng một adapter thực hiện cả đọc, ghi và xuất dữ liệu, nó có thể triển khai nhiều hợp đồng:

~~~ts
class SqlCatalog
  implements ProductReader, ProductWriter, ProductExporter {
  async findBySku(sku: string): Promise<Product | null> {
    // Truy vấn sản phẩm theo SKU.
    return null;
  }

  async search(query: string): Promise<Product[]> {
    // Tìm kiếm danh mục.
    return [];
  }

  async create(product: Product): Promise<void> {
    // Thêm sản phẩm.
  }

  async update(product: Product): Promise<void> {
    // Cập nhật sản phẩm.
  }

  async archive(sku: string): Promise<void> {
    // Lưu trữ sản phẩm.
  }

  async exportCsv(): Promise<Uint8Array> {
    // Tạo dữ liệu xuất.
    return new Uint8Array();
  }
}
~~~

Nơi lắp ghép phụ thuộc có thể truyền adapter này qua từng kiểu hợp đồng:

~~~ts
const catalog = new SqlCatalog();

const search = new ProductSearch(catalog);
const administration = new ProductAdministration(catalog);
const exportJob = new CatalogExportJob(catalog);
~~~

Client chỉ nhìn thấy kiểu interface mà constructor yêu cầu. Nhờ đó, một implementation dùng chung vẫn có thể phục vụ nhiều nhu cầu mà không làm mọi client phụ thuộc vào toàn bộ bề mặt API.

Trong hệ thống lớn, có thể dùng các adapter riêng nếu nhu cầu đọc, ghi và xuất có vòng đời, quyền hạn hoặc công nghệ khác nhau. Quyết định này nên dựa vào trách nhiệm và yêu cầu vận hành, không chỉ dựa vào số lượng interface.

## 5. Phân tách giao diện ở các lớp kiến trúc khác nhau

ISP không chỉ áp dụng cho interface trong một ngôn ngữ lập trình. Cùng một nguyên tắc có thể được sử dụng ở nhiều ranh giới.

### 5.1. Interface trong mã nguồn

Ở mức lớp hoặc module, client phụ thuộc vào abstraction mô tả đúng khả năng cần dùng. Điều này thường kết hợp với Dependency Inversion và dependency injection:

- Module nghiệp vụ định nghĩa hợp đồng cần thiết.
- Adapter triển khai hợp đồng đó.
- Composition root chọn implementation và truyền vào client.
- Unit test có thể thay adapter bằng fake chỉ cần triển khai hợp đồng nhỏ.

### 5.2. API cho người tiêu thụ

Một REST API lớn có thể gom nhiều thao tác vào một endpoint tổng quát hoặc một API client có nhiều quyền. Có thể tổ chức lại theo nhóm nhu cầu:

- API đọc danh mục.
- API quản trị danh mục.
- API giữ và giải phóng tồn kho.
- API tra cứu trạng thái đơn.
- API xử lý thanh toán.

Không nhất thiết mỗi nhóm phải là một dịch vụ hoặc hostname riêng. Chúng có thể là các route hoặc resource trong cùng một service. Điều cần đạt là hợp đồng, quyền truy cập và trách nhiệm được xác định rõ.

Ví dụ:

| Nhóm API | Nhu cầu | Quyền điển hình |
|---|---|---|
| Product Query | Tìm và đọc sản phẩm | Read |
| Product Administration | Tạo, sửa, lưu trữ sản phẩm | Write |
| Inventory Reservation | Giữ và giải phóng hàng | Reserve / Release |
| Order Status | Tra cứu trạng thái đơn | Read |
| Payment Operations | Ủy quyền hoặc hoàn tiền | Payment-specific |

Phân tách route không tự động tạo ra bảo mật. Hệ thống vẫn phải kiểm tra quyền ở phía server và xác thực người gọi cho từng thao tác.

### 5.3. Event contract và message consumer

Consumer thường chỉ cần một loại sự kiện hoặc một nhóm sự kiện có liên quan. Một event schema quá lớn chứa nhiều trường nội bộ khiến consumer phụ thuộc vào chi tiết không cần thiết.

Hãy công bố dữ liệu có ý nghĩa với bên nhận, quản lý version và tránh dùng một event tổng hợp làm nơi chứa mọi thông tin của toàn hệ thống. Nếu một consumer cần thêm dữ liệu, hãy cân nhắc một hợp đồng truy vấn riêng hoặc một sự kiện phù hợp với mục đích đó.

### 5.4. Quyền và phạm vi truy cập dữ liệu

Phân tách giao diện còn giúp giới hạn khả năng mà client được cấp. Một tiến trình báo cáo chỉ cần quyền đọc không nên nhận hợp đồng có khả năng xóa hoặc cập nhật dữ liệu nghiệp vụ.

Tuy nhiên, interface trong mã nguồn không thay thế kiểm soát quyền ở database, API gateway hoặc hệ thống nhận diện. Quyền thực tế cần được cấu hình và kiểm thử tại ranh giới bảo mật tương ứng.

## 6. Chọn mức phân tách phù hợp

### 6.1. Dấu hiệu interface đang quá lớn

Hãy xem xét tách interface khi:

- Client chỉ dùng một phần nhỏ trong tổng số phương thức.
- Các client khác nhau sử dụng những nhóm phương thức gần như không giao nhau.
- Implementation phải ném lỗi hoặc trả kết quả "không hỗ trợ" cho nhiều phương thức.
- Thay đổi một khả năng buộc các client không liên quan phải sửa.
- Hợp đồng kết hợp nhiều trách nhiệm hoặc nhiều quyền khác nhau.
- Một client cần mock rất nhiều phương thức chỉ để kiểm tra một hành vi đơn giản.

Đây là tín hiệu để điều tra, không phải quy tắc đếm máy móc. Một interface có nhiều phương thức vẫn có thể hợp lý nếu chúng thuộc cùng một khả năng và được các client sử dụng như một nhóm.

### 6.2. Dấu hiệu phân tách quá mức

Phân tách cũng có thể đi quá xa:

- Mỗi phương thức có một interface riêng dù các phương thức luôn được dùng cùng nhau.
- Client phải nhận quá nhiều phụ thuộc nhỏ chỉ để thực hiện một thao tác nghiệp vụ đơn giản.
- Các interface không thể diễn giải bằng một tên vai trò hoặc khả năng rõ ràng.
- Thay đổi một quy tắc đơn giản buộc phải cập nhật hàng loạt hợp đồng chỉ có một phương thức.
- Một lớp điều phối chỉ làm nhiệm vụ ghép nhiều interface vụn vặt mà không tạo ra ý nghĩa nghiệp vụ.

Khi đó, hãy nhóm lại các thao tác có cùng mục đích, cùng client và cùng lý do thay đổi. ISP hướng đến phụ thuộc cần thiết và gắn kết, không hướng đến số lượng interface tối đa.

### 6.3. Bảng quyết định

| Câu hỏi | Nếu câu trả lời là Có | Hướng xử lý |
|---|---|---|
| Client có phương thức không bao giờ dùng không? | Có phụ thuộc dư thừa | Xem xét tách theo nhu cầu |
| Các phương thức có phục vụ những vai trò khác nhau không? | Hợp đồng có thể chứa nhiều trách nhiệm | Nhóm lại theo khả năng |
| Các phương thức luôn được sử dụng cùng nhau không? | Chúng có thể thuộc một hợp đồng gắn kết | Giữ chung nếu hợp lý |
| Implementation thường báo không hỗ trợ phương thức? | Hợp đồng không phản ánh khả năng thật | Tách theo capability |
| Client phải ghép quá nhiều interface nhỏ? | Hợp đồng có thể bị chia vụn | Nhóm các thao tác liên quan |
| Quyền đọc và ghi khác nhau rõ rệt? | Có ranh giới quyền cần bảo vệ | Tách hợp đồng và kiểm tra authorization |

## 7. Kết hợp ISP với Dependency Inversion và dependency injection

ISP xác định client cần hợp đồng nào. Dependency Inversion định hướng module cấp cao phụ thuộc vào abstraction phù hợp. Dependency injection đưa implementation vào client từ bên ngoài.

Ví dụ, use case đặt hàng chỉ cần giữ hàng:

~~~ts
interface StockReservation {
  reserve(input: {
    sku: string;
    quantity: number;
    requestId: string;
  }): Promise<{ reservationId: string }>;
}

class PlaceOrder {
  constructor(
    private readonly stock: StockReservation,
  ) {}

  async execute(
    sku: string,
    quantity: number,
    requestId: string,
  ): Promise<string> {
    const result = await this.stock.reserve({
      sku,
      quantity,
      requestId,
    });

    return result.reservationId;
  }
}
~~~

Use case này không cần biết cách giải phóng reservation, điều chỉnh số lượng hay xuất báo cáo. Một use case hủy đơn có thể phụ thuộc vào hợp đồng khác:

~~~ts
interface StockRelease {
  release(input: {
    reservationId: string;
    requestId: string;
  }): Promise<void>;
}
~~~

Một adapter có thể triển khai cả hai interface. Nơi lắp ghép phụ thuộc truyền đúng capability cho từng client:

~~~ts
const inventoryAdapter = new InventoryAdapter(database);

const placeOrder = new PlaceOrder(inventoryAdapter);
const cancelOrder = new CancelOrder(inventoryAdapter);
~~~

Các constructor giới hạn bề mặt mà từng use case có thể sử dụng. Đây là cách phối hợp ba ý tưởng:

- ISP giữ hợp đồng vừa đủ cho client.
- Dependency Inversion giữ phụ thuộc vào abstraction.
- Dependency injection quyết định implementation cụ thể tại composition root.

## 8. Kiểm thử sau khi phân tách

### 8.1. Unit test theo hợp đồng client cần

Khi client phụ thuộc vào interface nhỏ, fake trong unit test chỉ cần triển khai hành vi mà client sử dụng:

~~~ts
const calls: Array<{
  sku: string;
  quantity: number;
  requestId: string;
}> = [];

const fakeStock: StockReservation = {
  async reserve(input) {
    calls.push(input);
    return { reservationId: "res-101" };
  },
};

const useCase = new PlaceOrder(fakeStock);

const reservationId = await useCase.execute(
  "BOOK-01",
  2,
  "req-101",
);

if (reservationId !== "res-101") {
  throw new Error("Unexpected reservation result");
}

if (calls.length !== 1 || calls[0].quantity !== 2) {
  throw new Error("Unexpected reserve call");
}
~~~

Bài kiểm thử tập trung vào hành vi của PlaceOrder. Nó không cần giả lập các thao tác scan, fax hoặc hoàn tiền nếu use case không sử dụng chúng.

### 8.2. Contract test cho implementation

Khi một adapter triển khai nhiều interface, cần kiểm tra từng hợp đồng mà adapter công bố:

- ProductReader trả kết quả tìm kiếm theo quy ước đã công bố.
- ProductWriter bảo vệ quy tắc cập nhật và xử lý xung đột.
- StockReservation xử lý request lặp theo idempotency contract.
- StockRelease chỉ giải phóng reservation hợp lệ.

Có thể dùng cùng một bộ contract test cho nhiều adapter nếu chúng phải tuân thủ cùng hành vi.

### 8.3. Integration test và kiểm thử quyền

Unit test không xác nhận cấu hình quyền ở hệ thống thật. Hãy bổ sung integration test hoặc kiểm thử bảo mật phù hợp để xác nhận:

- Client chỉ được phép gọi các thao tác được cấp.
- API từ chối yêu cầu ghi khi caller chỉ có quyền đọc.
- Adapter xử lý đúng schema, transaction và lỗi tài nguyên.
- Các implementation khác nhau vẫn đáp ứng cùng hợp đồng ở phạm vi cam kết.

Phân tách interface giúp mô hình hóa quyền sử dụng trong mã, nhưng authorization phải được thực thi tại ranh giới có thể bị gọi từ bên ngoài.

## 9. Refactor một interface lớn theo từng bước

Khi hệ thống đã có nhiều client phụ thuộc vào interface lớn, không nên tách bằng cách đổi tên hàng loạt mà chưa hiểu các bên sử dụng.

1. **Tìm mọi client:** xác định nơi inject, gọi hoặc mock interface hiện tại.
2. **Lập ma trận sử dụng:** ghi phương thức nào được từng client sử dụng.
3. **Nhóm theo nhu cầu:** xác định các capability có cùng mục đích và cùng nhóm client.
4. **Định nghĩa hợp đồng mới:** chọn tên theo vai trò hoặc khả năng, làm rõ đầu vào, đầu ra và lỗi.
5. **Cập nhật implementation:** cho adapter triển khai các interface phù hợp; không thêm phương thức giả chỉ để thỏa hợp đồng.
6. **Chuyển client từng nhóm:** thay phụ thuộc lớn bằng hợp đồng nhỏ mà client thực sự cần.
7. **Kiểm thử hợp đồng:** xác minh các adapter và client giữ đúng hành vi.
8. **Loại bỏ hợp đồng cũ:** chỉ sau khi không còn client sử dụng và kế hoạch tương thích đã hoàn tất.
9. **Cập nhật tài liệu:** ghi lại client, capability, adapter và quyền truy cập tương ứng.

Nếu interface là API công khai được nhiều hệ thống bên ngoài sử dụng, cần kế hoạch versioning và thời gian chuyển đổi. Không thể giả định việc đổi interface nội bộ tương đương với thay đổi API công khai.

## 10. Những lỗi thiết kế thường gặp

### 10.1. Chia theo lớp thay vì theo nhu cầu

Tạo interface cho từng lớp hoặc từng phương thức có thể khiến hợp đồng phản ánh cấu trúc triển khai thay vì khả năng nghiệp vụ. Hãy bắt đầu từ client và trách nhiệm mà nó cần.

### 10.2. Dùng interface lớn làm nơi gom mọi thứ

Một interface tên chung như ApplicationService hoặc Manager có thể trở thành nơi tập hợp nhiều trách nhiệm. Hãy kiểm tra các nhóm client và lý do thay đổi của từng nhóm.

### 10.3. Dùng interface nhỏ để né trách nhiệm

Nếu một thao tác cần nhiều bước nghiệp vụ có liên quan, tách chúng thành nhiều interface không có nghĩa là client phải tự điều phối mọi chi tiết. Có thể cung cấp một use case hoặc facade có ý nghĩa nghiệp vụ, trong khi các capability nội bộ vẫn được phân tách ở nơi phù hợp.

### 10.4. Nhầm ISP với giới hạn quyền bảo mật

Một interface chỉ có phương thức đọc không tự bảo đảm người dùng không thể ghi dữ liệu nếu API hoặc database vẫn cấp quyền ghi. Hãy kiểm soát quyền thực tế tại server, gateway và storage.

### 10.5. Tạo quá nhiều hợp đồng trùng lặp

Nếu nhiều interface mô tả cùng một hành vi nhưng khác tên, nhóm phải duy trì nhiều định nghĩa và adapter. Có thể dùng một abstraction chung khi ngữ nghĩa và vòng đời thực sự giống nhau. Chỉ tách khi client có nhu cầu, quyền hoặc lý do thay đổi khác biệt.

## 11. Checklist đánh giá giao diện

Trước khi chấp nhận một interface hoặc API, hãy tự kiểm tra:

- [ ] Đã xác định client nào sử dụng hợp đồng chưa?
- [ ] Mỗi client chỉ phụ thuộc vào các thao tác cần cho trách nhiệm của nó chưa?
- [ ] Các thao tác trong một interface có cùng mục đích và lý do thay đổi không?
- [ ] Có implementation nào phải báo không hỗ trợ những phương thức trong hợp đồng không?
- [ ] Tên interface có diễn tả được vai trò hoặc capability không?
- [ ] Client cần nhiều khả năng có thể kết hợp các interface rõ ràng không?
- [ ] Implementation có thể triển khai nhiều interface mà không làm lộ chi tiết nội bộ không?
- [ ] Quyền đọc, ghi và thao tác nhạy cảm có được kiểm tra tại ranh giới bảo mật không?
- [ ] Có unit test cho client và contract test cho implementation không?
- [ ] Việc tách có giảm phụ thuộc và tác động thay đổi mà không tạo ra quá nhiều hợp đồng vụn không?
- [ ] API công khai có kế hoạch tương thích và versioning khi cần không?

**Kết luận:** Phân tách giao diện theo nhóm nhu cầu sử dụng giúp mỗi client chỉ phụ thuộc vào những khả năng cần thiết. Hãy nhóm thao tác theo vai trò, mục đích và lý do thay đổi; giữ hợp đồng đủ nhỏ nhưng vẫn gắn kết; kết hợp nhiều capability ở client thực sự cần chúng; và kiểm thử hợp đồng tại ranh giới. Khi được phối hợp với Dependency Inversion và dependency injection, ISP giúp giảm liên kết không cần thiết, tăng khả năng thay thế implementation và giới hạn tác động dây chuyền khi hệ thống phát triển.

