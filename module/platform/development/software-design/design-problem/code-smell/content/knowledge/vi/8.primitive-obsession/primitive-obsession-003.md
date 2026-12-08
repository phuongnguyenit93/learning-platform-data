# Nhận diện chuỗi biểu diễn tiền, mã định danh, địa chỉ và trạng thái

Giả sử một hệ thống bán hàng truyền cùng lúc bốn chuỗi: **"12.30"** là số tiền, **"ORD-A1B2C3"** là mã đơn hàng, **"12 Đường A, Quận B"** là địa chỉ và **"confirmed"** là trạng thái. Với TypeScript, cả bốn đều có thể được khai báo là **string**. Trình biên dịch không tự biết rằng một chuỗi phải được cộng theo quy tắc tiền tệ, một chuỗi không được nhầm với mã khách hàng, địa chỉ cần phục vụ giao hàng, còn trạng thái chỉ được chuyển theo những bước hợp lệ.

Đó là điểm xuất phát để nhận diện **Primitive Obsession (ám ảnh kiểu nguyên thủy)**: dùng các kiểu đơn giản như string, number hoặc boolean để mang nhiều ý nghĩa miền nghiệp vụ, khiến quy tắc xác thực và thao tác hợp lệ phải được tái diễn giải ở nhiều nơi. Tuy nhiên, **không phải cứ thấy string là code smell**. Dữ liệu trong JSON, biểu mẫu, log và giao diện nhập thường bắt đầu là chuỗi; nhiều giá trị tự do hoặc rất cục bộ cũng không cần một lớp riêng.

Bài học tập trung vào cách phân biệt **string là hình thức biểu diễn** với **khái niệm nghiệp vụ được string đại diện**, xét cụ thể tiền, mã định danh, địa chỉ và trạng thái. Cách đánh giá nhất quán với học phần Code Smell: dùng ngữ cảnh, test và bằng chứng bảo trì để quyết định khi nào nên tạo value object, kiểu chuyên biệt, enum hay API chuyển trạng thái; tránh thay thế mọi primitive một cách máy móc.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chỉ ra vì sao hai chuỗi có cùng kiểu kỹ thuật vẫn có thể mang **ngữ nghĩa, đơn vị, quy tắc và vòng đời khác nhau**.
2. Nhận diện dấu hiệu Primitive Obsession trong các luồng xử lý **tiền**, **mã định danh**, **địa chỉ** và **trạng thái**.
3. Phân biệt **đầu vào chưa tin cậy**, **giá trị miền đã được kiểm chứng** và **hình thức tuần tự hóa** dùng để trao đổi dữ liệu.
4. Áp dụng các kỹ thuật như **Replace Primitive with Object**, **Introduce Parameter Object**, kiểu ID chuyên biệt, union/enum và API chuyển trạng thái khi có lý do thiết kế rõ.
5. Giữ đúng hành vi bằng test và đánh giá rủi ro về tính tương thích, độ phức tạp, hiệu năng và phạm vi thay đổi.

## 2. String là kiểu lưu trữ, chưa chắc là kiểu nghiệp vụ

Một string có thể biểu diễn văn bản tự do, số tiền, số điện thoại, mã khách hàng, ngày hẹn, trạng thái, địa chỉ hoặc một đoạn JSON. Các giá trị này có thể trông giống nhau ở mức ký tự nhưng **khác nhau về các thao tác hợp lệ**.

| Giá trị | Dạng chuỗi có thể gặp | Câu hỏi mà kiểu string đơn thuần không trả lời |
| --- | --- | --- |
| Tiền | **"12.30"** | Tiền tệ nào? Số thập phân có hợp lệ không? Có được cộng với giá trị khác tiền tệ không? |
| Mã định danh | **"ORD-A1B2C3"** | ID của đơn, khách hay thanh toán? Format này có thuộc hệ thống hiện tại không? |
| Địa chỉ | **"12 Đường A, Quận B"** | Có quốc gia, thành phố, mã bưu chính hoặc dòng địa chỉ bổ sung chưa? Có đủ để giao hàng không? |
| Trạng thái | **"paid"** | Trạng thái của thanh toán hay đơn hàng? Từ trạng thái hiện tại có được chuyển tới giá trị này không? |
| Văn bản tự do | **"Giao hàng sau 17 giờ"** | Đây có thể thực sự chỉ là một lời nhắn, không cần tạo đối tượng nghiệp vụ riêng |

**Primitive Obsession** đáng nghi khi mã có một hoặc nhiều dấu hiệu:

- Cùng một kiểu **string** được dùng thay cho nhiều khái niệm khiến đối số dễ bị truyền nhầm thứ tự.
- Cùng quy tắc parse, kiểm tra định dạng hoặc đổi đơn vị xuất hiện lặp lại ở nhiều module.
- Các hàm cứ phải hỏi chuỗi chứa ký tự nào, prefix nào hoặc có bằng một “magic string” nào để quyết định nghiệp vụ.
- Các giá trị liên quan luôn đi theo một nhóm tham số dài, nhưng không có một khái niệm hoặc hợp đồng đặt tên cho nhóm đó.
- Code liên tục tự ghép/tách chuỗi rồi giả định dữ liệu đã hợp lệ.
- Một string có thể bị cập nhật trực tiếp mà không kiểm tra trạng thái trước đó hoặc quyền chuyển trạng thái.

Nhưng không nên lập tức thay mọi string bằng class. Cần kiểm tra **ý nghĩa nào thực sự cần bảo vệ**, tần suất thay đổi, số nơi tiêu thụ dữ liệu và chi phí bổ sung của kiểu chuyên biệt.

### 2.1. Ranh giới quan trọng: dữ liệu chưa tin cậy và dữ liệu miền

~~~mermaid
flowchart LR
    A["HTTP / form / JSON: chuỗi thô"] --> B["Parse, xác thực cấu trúc"]
    B --> C["Giá trị miền có ý nghĩa"]
    C --> D["Quy tắc và hành vi nghiệp vụ"]
    D --> E["Serialize theo hợp đồng API / lưu trữ"]
~~~

Ở ranh giới HTTP, **string là bình thường**: đó là cách nhiều giao thức trao đổi dữ liệu. Primitive Obsession thường nảy sinh khi phần còn lại của ứng dụng vẫn phải coi mọi giá trị là string rồi liên tục đoán và kiểm tra lại ý nghĩa của chúng. Việc chuyển đổi có kiểm chứng tại biên giúp code bên trong làm việc với **những giá trị đã có hợp đồng**.

Ngược lại, kiểu TypeScript chuyên biệt chỉ bảo vệ tại thời điểm biên dịch. Dữ liệu từ mạng hoặc database vẫn cần **xác thực runtime**; một phép ép kiểu bằng **as** không tự kiểm tra dữ liệu.

## 3. Tiền: chuỗi số thập phân không chứa đủ quy tắc tiền tệ

### 3.1. Dấu hiệu đáng nghi

~~~ts
function calculateInvoiceTotal(price: string, shipping: string): string {
  return String(Number(price) + Number(shipping));
}

calculateInvoiceTotal("0.10", "0.20"); // Có thể ra "0.30000000000000004".
~~~

Ví dụ trên có nhiều vấn đề khác nhau:

1. **"0.10"** không nói là USD, VND hay một đơn vị khác.
2. **Number** dùng số thực dấu phẩy động, có những số thập phân không biểu diễn chính xác; kết quả có thể lệch nếu cộng và làm tròn tùy tiện.
3. **Number("")** cho ra 0, **Number("1e3")** cho ra 1000; cả hai có thể không phù hợp hợp đồng nhập số tiền.
4. Không có quy tắc về số chữ số thập phân, số âm, độ lớn tối đa hoặc tiền tệ tương thích.
5. Kết quả trả lại string buộc những nơi dùng tiếp tục tự parse và quyết định format.

Đây là một ví dụ **có nguy cơ Primitive Obsession**, vì luật kiểm tra và phép toán tiền tệ đang bị suy ra từ string ở từng điểm dùng. Nếu chỉ cần hiển thị số tiền đã được tính đúng từ domain, một chuỗi đã định dạng trên UI hoàn toàn có thể phù hợp.

### 3.2. Mô hình rõ nghĩa: đơn vị nhỏ nhất và tiền tệ

Với hệ thống đơn giản chỉ sử dụng USD, có thể biểu diễn số tiền theo **cent**, dùng số nguyên và một kiểu có trách nhiệm. Ví dụ dưới đây dùng **bigint** để tránh sai số số thực khi cộng số nguyên; hệ thống thực tế còn cần giới hạn số tiền theo hợp đồng của mình.

~~~ts
class UsdAmount {
  private constructor(readonly cents: bigint) {}

  static fromDecimalString(raw: string): UsdAmount {
    const match = /^(\d+)(?:\.(\d{1,2}))?$/.exec(raw);
    if (!match) throw new Error("INVALID_USD_AMOUNT");

    const whole = BigInt(match[1]);
    const fraction = BigInt((match[2] ?? "").padEnd(2, "0"));
    return new UsdAmount(whole * 100n + fraction);
  }

  add(other: UsdAmount): UsdAmount {
    return new UsdAmount(this.cents + other.cents);
  }

  toDecimalString(): string {
    const whole = this.cents / 100n;
    const fraction = (this.cents % 100n).toString().padStart(2, "0");
    return whole.toString() + "." + fraction;
  }
}

const total = UsdAmount.fromDecimalString("0.10")
  .add(UsdAmount.fromDecimalString("0.20"));

console.log(total.toDecimalString()); // "0.30"
~~~

Ví dụ này chủ ý chỉ chấp nhận **số tiền USD không âm**, với tối đa hai chữ số thập phân và dấu chấm làm dấu phân cách, không cho phép ký hiệu tiền, dấu phẩy hoặc dấu cách. **UsdAmount** gom quy tắc parse, đơn vị và phép cộng ở một nơi, vì vậy người gọi không thể vô tình cộng một **CustomerId** vào tiền.

Cần chú ý giới hạn của ví dụ:

- **VND, JPY** và nhiều tiền tệ khác có quy tắc đơn vị nhỏ nhất khác USD; không được mặc định mọi tiền tệ đều có hai chữ số thập phân.
- **bigint** không tự serialize thành JSON bằng cách gọi **JSON.stringify** thông thường. Ranh giới API phải chuyển thành chuỗi decimal hoặc định dạng đã thỏa thuận.
- Nếu hỗ trợ đa tiền tệ, mô hình cần **mã tiền tệ** cùng phép toán chỉ cho phép cộng khi tiền tệ tương thích; chuyển đổi ngoại tệ là nghiệp vụ riêng với tỷ giá và thời điểm.
- Chia, phân bổ, thuế, làm tròn theo đơn vị và giới hạn giá trị cần chính sách cụ thể; lớp trên chưa xử lý những trường hợp đó.

Đặt tên **Money**, **UsdAmount** hay **Price** phải phản ánh đúng phạm vi. Giá niêm yết, số tiền thực thu và số tiền đã hoàn có thể cùng kiểu đơn vị nhưng vẫn có **ý nghĩa và vòng đời riêng**.

### 3.3. Khi nào string vẫn hợp lý cho tiền?

Ở form nhập **"12.30"** hoặc JSON public API quy định tiền dưới dạng string decimal, việc sử dụng string là bình thường. Vấn đề là **phân tích và kiểm tra tại biên**, rồi truyền giá trị đã được kiểm chứng vào logic tính toán. Nếu chỉ lưu một chuỗi để hiển thị nguyên trạng nội dung thông báo, có thể không cần một đối tượng Money.

## 4. Mã định danh: các chuỗi giống nhau về kiểu nhưng khác vai trò

### 4.1. Dấu hiệu: truyền nhầm ID vẫn được trình biên dịch chấp nhận

~~~ts
function loadOrder(orderId: string): Promise<OrderRecord> {
  // Ví dụ chữ ký: truy vấn đơn hàng theo ID.
  throw new Error("NOT_IMPLEMENTED");
}

function loadCustomer(customerId: string): Promise<CustomerRecord> {
  throw new Error("NOT_IMPLEMENTED");
}

declare const customerId: string;
loadOrder(customerId); // Về kiểu string vẫn hợp lệ, nhưng sai miền.
~~~

Các kiểu **OrderRecord** và **CustomerRecord** chỉ là mô hình minh họa. Điểm quan trọng là một chuỗi mã khách hàng có thể bị truyền vào hàm tải đơn hàng mà TypeScript không phản đối.

Khi hệ thống có nhiều ID, kiểu primitive chung làm tăng nguy cơ nhầm **orderId**, **customerId**, **invoiceId**, **paymentId**; việc sửa chỉ dựa vào tên tham số rất dễ bị bỏ sót trong các hàm nhiều đối số.

### 4.2. Kiểu định danh chuyên biệt và xác thực tại biên

Một lựa chọn gọn trong TypeScript là **branded type**: tại runtime dữ liệu vẫn là string, nhưng trình biên dịch phân biệt những loại ID khác nhau.

~~~ts
declare const idBrand: unique symbol;

type OrderId = string & {
  readonly [idBrand]: "OrderId";
};

type CustomerId = string & {
  readonly [idBrand]: "CustomerId";
};

function parseOrderId(value: unknown): OrderId {
  if (
    typeof value !== "string" ||
    !/^ORD-[A-Z0-9]{6}$/.test(value)
  ) {
    throw new Error("INVALID_ORDER_ID");
  }
  return value as OrderId;
}

function parseCustomerId(value: unknown): CustomerId {
  if (
    typeof value !== "string" ||
    !/^CUS-[A-Z0-9]{6}$/.test(value)
  ) {
    throw new Error("INVALID_CUSTOMER_ID");
  }
  return value as CustomerId;
}

function findOrder(id: OrderId): void {
  // Sử dụng ID đơn hàng đã được xác thực.
}

const orderId = parseOrderId("ORD-A1B2C3");
const customerId = parseCustomerId("CUS-A1B2C3");
findOrder(orderId);
// findOrder(customerId); // TypeScript báo lỗi kiểu.
~~~

Các pattern **ORD-** và **CUS-** chỉ để minh họa một **hợp đồng định dạng giả định**; không nên áp vào hệ thống thật nếu ID là UUID, ULID, số tăng dần hoặc chuỗi opaque không có prefix. Nếu một ID được cấp bởi hệ thống ngoài, chỉ kiểm tra những gì giao thức thực sự bảo đảm.

**Branded type là hàng rào tại compile time**, không phải cơ chế bảo mật: lập trình viên vẫn có thể ép kiểu, và dữ liệu từ JSON/database không tự thành OrderId. Vì thế, **parseOrderId** là nơi kiểm tra runtime, đồng thời tập trung quy tắc định dạng. Có thể dùng value object thực thụ nếu ID cần hành vi, chuẩn hóa, so sánh, hoặc ranh giới runtime phức tạp hơn.

### 4.3. Phân biệt hợp lệ về cấu trúc và tồn tại trong nghiệp vụ

Một mã đơn hàng đúng format **không chứng minh đơn đó tồn tại**. Việc xác thực cấu trúc khác với kiểm tra kho dữ liệu, quyền truy cập hay quan hệ sở hữu. Đừng đặt tên **validateOrderExists** cho hàm chỉ kiểm tra regex. Nên thể hiện đúng:

- **parseOrderId**: đọc và kiểm tra dạng biểu diễn.
- **findOrder**: truy vấn một đơn có ID phù hợp.
- **canAccessOrder**: kiểm tra quyền truy cập theo ngữ cảnh người dùng.

Ba thao tác này có thể ở các tầng khác nhau. Kiểu ID chuyên biệt giúp giảm nhầm lẫn nhưng không thay thế xác thực quyền hay ràng buộc dữ liệu.

## 5. Địa chỉ: chuỗi tự do, value object hay dữ liệu nhiều thành phần?

### 5.1. Nguy cơ của một chuỗi địa chỉ

~~~ts
function createShipment(address: string): void {
  const parts = address.split(",");
  const city = parts[1]?.trim();
  // Giả định mọi địa chỉ đều có cấu trúc dấu phẩy như nhau.
  console.log(city);
}
~~~

Một địa chỉ dạng **"Số nhà, đường, thành phố, quốc gia"** rất dễ biến thành dữ liệu không đáng tin nếu nhiều module tự phân tách. Quy ước địa chỉ có thể khác nhau theo quốc gia, ngôn ngữ và thói quen nhập liệu. Dấu phẩy có thể xuất hiện ngay trong tên tòa nhà; một địa chỉ thiếu thông tin hoặc chứa địa danh đặc biệt không nhất thiết phân tách theo một cấu trúc chung.

Nếu hệ thống cần tính phí vận chuyển theo quốc gia, tạo nhãn theo thành phố và kiểm tra vùng phục vụ, một string duy nhất **không cung cấp đầy đủ các trường có nghĩa**.

### 5.2. Kiểu dữ liệu phản ánh nhu cầu thực

~~~ts
type PostalAddress = Readonly<{
  line1: string;
  line2?: string;
  city: string;
  countryCode: string;
  postalCode?: string;
}>;

function createPostalAddress(input: {
  line1: string;
  line2?: string;
  city: string;
  countryCode: string;
  postalCode?: string;
}): PostalAddress {
  const line1 = input.line1.trim();
  const city = input.city.trim();
  const countryCode = input.countryCode.trim().toUpperCase();

  if (!line1 || !city || !/^[A-Z]{2}$/.test(countryCode)) {
    throw new Error("INVALID_ADDRESS_FIELDS");
  }

  return Object.freeze({
    line1,
    ...(input.line2?.trim() ? { line2: input.line2.trim() } : {}),
    city,
    countryCode,
    ...(input.postalCode?.trim()
      ? { postalCode: input.postalCode.trim() }
      : {})
  });
}

const shippingAddress = createPostalAddress({
  line1: "12 Example Street",
  city: "Ho Chi Minh City",
  countryCode: "VN"
});
~~~

**PostalAddress** là ví dụ về một nhóm dữ liệu có ý nghĩa chung. Factory kiểm tra các field tối thiểu của **hợp đồng minh họa**, trả về object không thể gán lại theo kiểu TypeScript và được đóng băng ở runtime ở cấp nông.

Nhưng **đây không phải bộ xác thực địa chỉ giao hàng toàn cầu**:

- Hai ký tự chữ cái chưa chứng minh **countryCode** thực sự thuộc danh sách quốc gia được hỗ trợ.
- Một số quốc gia hoặc vùng có cấu trúc địa chỉ khác; không nên bắt buộc mã bưu chính theo một regex duy nhất.
- Địa chỉ tồn tại và giao được hàng có thể cần dữ liệu tham chiếu, chuẩn hóa của đơn vị vận chuyển hoặc xác nhận từ người nhận.
- **Object.freeze** chỉ đóng băng các thuộc tính ở cấp trực tiếp; nếu object chứa dữ liệu lồng nhau thì phải cân nhắc cơ chế bất biến phù hợp.
- Địa chỉ nhận hàng và địa chỉ xuất hóa đơn có thể giống về field nhưng khác quy tắc nghiệp vụ; không nên tự gộp nếu chúng cần thay đổi độc lập.

Một địa chỉ viết tự do cho ghi chú nội bộ hoặc sản phẩm chưa cần xử lý từng thành phần vẫn có thể là **string phù hợp**. **Introduce Parameter Object** có giá trị khi các field liên quan thường được truyền cùng nhau hoặc cần được xác thực, so sánh, định dạng theo cùng hợp đồng.

### 5.3. Địa chỉ không phải một khối dữ liệu bất biến mãi mãi

Người dùng có thể cập nhật địa chỉ tài khoản; đơn hàng đã đặt có thể cần giữ **ảnh chụp địa chỉ giao tại thời điểm xác nhận**. Vì vậy cần hỏi **ai sở hữu bản địa chỉ nào và nó có được thay đổi theo địa chỉ hồ sơ không**. Tạo value object chỉ giải quyết hình dạng giá trị, còn quyền sở hữu và vòng đời vẫn là bài toán thiết kế riêng.

## 6. Trạng thái: string hằng chưa bảo vệ được vòng đời

### 6.1. Lỗi gõ và giá trị không thuộc tập hợp cho phép

~~~ts
function sendOrder(order: { status: string }): void {
  if (order.status === "confirmed") {
    order.status = "shippd"; // Gõ sai nhưng string vẫn hợp lệ.
  }
}
~~~

Một trường **status: string** cho phép mọi giá trị, kể cả lỗi gõ. Thêm **union type** hoặc enum là bước nhỏ để mô tả tập giá trị:

~~~ts
type OrderStatus = "draft" | "confirmed" | "shipped" | "cancelled";

function renderOrderStatus(status: OrderStatus): string {
  switch (status) {
    case "draft": return "Nháp";
    case "confirmed": return "Đã xác nhận";
    case "shipped": return "Đã gửi hàng";
    case "cancelled": return "Đã hủy";
  }
}
~~~

TypeScript giúp ngăn **"shippd"** trong code đã kiểm tra kiểu, nhưng union **không bảo đảm chuyển trạng thái đúng**. Một lệnh gán trực tiếp từ **draft** sang **shipped** vẫn có thể biên dịch nếu field được phép gán.

### 6.2. Quy tắc chuyển trạng thái cần hành vi

~~~ts
class Order {
  private phase: OrderStatus = "draft";

  get status(): OrderStatus {
    return this.phase;
  }

  confirm(): void {
    if (this.phase !== "draft") {
      throw new Error("CANNOT_CONFIRM");
    }
    this.phase = "confirmed";
  }

  ship(): void {
    if (this.phase !== "confirmed") {
      throw new Error("CANNOT_SHIP");
    }
    this.phase = "shipped";
  }

  cancel(): void {
    if (this.phase !== "draft" && this.phase !== "confirmed") {
      throw new Error("CANNOT_CANCEL");
    }
    this.phase = "cancelled";
  }
}
~~~

Lớp **Order** giữ trạng thái nội bộ và chỉ cho phép các chuyển tiếp được định nghĩa trong mô hình ví dụ. Không có setter công khai để caller tùy ý gán **status**. Đây là cách giải quyết **vòng đời**, rộng hơn việc thay string bằng enum.

Trong sản phẩm thật, chuyển sang **shipped** có thể cần mã vận đơn, xác nhận thanh toán và kiểm tra tồn kho; những điều kiện này phải được xác định từ nghiệp vụ và kiểm chứng bằng test. Hủy đơn có thể dẫn đến hoàn tiền hoặc giải phóng hàng giữ chỗ. Ví dụ trên **chỉ minh họa kỹ thuật kiểm soát chuyển tiếp**, không phải vòng đời hoàn chỉnh.

### 6.3. Đừng nhầm trạng thái của các đối tượng khác nhau

**paid** là một trạng thái có thể thuộc **Payment**, trong khi **confirmed** và **shipped** có thể thuộc **Order**. Nếu cùng dùng **status: string**, việc gán **"paid"** vào trạng thái đơn hàng có thể lọt qua code. Dùng **OrderStatus** và **PaymentStatus** phân biệt hai khái niệm, rồi để thành phần thích hợp điều phối quan hệ giữa chúng.

Khi lưu/đọc từ JSON hoặc database, chuỗi trạng thái vẫn cần parse và kiểm tra:

~~~ts
function parseOrderStatus(value: unknown): OrderStatus {
  if (
    value === "draft" ||
    value === "confirmed" ||
    value === "shipped" ||
    value === "cancelled"
  ) {
    return value;
  }
  throw new Error("INVALID_ORDER_STATUS");
}
~~~

**Đúng tập giá trị** không có nghĩa trạng thái sau đó **đúng so với trạng thái trước**. Đây là hai lớp kiểm chứng khác nhau: kiểm tra cấu trúc khi nhận dữ liệu và kiểm tra quy tắc chuyển tiếp khi thực hiện hành vi.

## 7. Ví dụ tổng hợp: bốn chuỗi đi vào một yêu cầu

Một endpoint nhận yêu cầu tạo lệnh vận chuyển. Mã nguồn ban đầu có thể trông ngắn gọn:

~~~ts
function registerShipment(
  orderId: string,
  customerId: string,
  declaredValue: string,
  shipTo: string,
  status: string
): void {
  if (status === "confirmed") {
    console.log(orderId, customerId, Number(declaredValue), shipTo);
  }
}
~~~

Hàm này không có cách phân biệt mã đơn với mã khách; có thể nhận số tiền sai format, địa chỉ thiếu dữ liệu, trạng thái gõ sai hoặc trạng thái đúng về mặt chữ nhưng không hợp lệ theo vòng đời. Việc chỉ nhìn **số dòng** không bộc lộ rủi ro.

Một cách tổ chức có ý nghĩa hơn là phân biệt **DTO đầu vào** với **command đã được kiểm chứng**, mỗi trường có quy tắc phù hợp:

~~~ts
type ShipmentRequestDto = {
  orderId: unknown;
  customerId: unknown;
  declaredValueUsd: unknown;
  shippingAddress: unknown;
  orderStatus: unknown;
};

type RegisterShipmentCommand = Readonly<{
  orderId: OrderId;
  customerId: CustomerId;
  declaredValue: UsdAmount;
  shippingAddress: PostalAddress;
  orderStatus: OrderStatus;
}>;

function parseShipmentRequest(
  raw: ShipmentRequestDto
): RegisterShipmentCommand {
  if (typeof raw.declaredValueUsd !== "string") {
    throw new Error("INVALID_DECLARED_VALUE");
  }
  if (
    typeof raw.shippingAddress !== "object" ||
    raw.shippingAddress === null ||
    Array.isArray(raw.shippingAddress)
  ) {
    throw new Error("INVALID_ADDRESS");
  }

  const address = raw.shippingAddress as Record<string, unknown>;
  if (
    typeof address.line1 !== "string" ||
    typeof address.city !== "string" ||
    typeof address.countryCode !== "string" ||
    (address.line2 !== undefined && typeof address.line2 !== "string") ||
    (address.postalCode !== undefined &&
      typeof address.postalCode !== "string")
  ) {
    throw new Error("INVALID_ADDRESS");
  }

  return {
    orderId: parseOrderId(raw.orderId),
    customerId: parseCustomerId(raw.customerId),
    declaredValue: UsdAmount.fromDecimalString(raw.declaredValueUsd),
    shippingAddress: createPostalAddress({
      line1: address.line1,
      line2: address.line2 as string | undefined,
      city: address.city,
      countryCode: address.countryCode,
      postalCode: address.postalCode as string | undefined
    }),
    orderStatus: parseOrderStatus(raw.orderStatus)
  };
}
~~~

Ví dụ kết hợp các hàm và kiểu đã giới thiệu; các khai báo được đặt trong cùng chương để học theo thứ tự, không phải một file độc lập có đủ API lưu trữ. **parseShipmentRequest** chỉ chịu trách nhiệm **kiểm tra hình dạng và ngữ nghĩa đầu vào**. Nó chưa chứng minh đơn tồn tại, khách có quyền tạo lệnh vận chuyển, số tiền khai báo khớp số tiền của đơn hoặc đơn thực sự được phép chuyển sang shipped.

Trong triển khai thực tế, use case cần **nạp trạng thái có thẩm quyền** từ repository, xác minh quan hệ đơn–khách, quyền thao tác và yêu cầu chuyển trạng thái qua domain. **Không nên tin trường orderStatus được gửi từ client để quyết định rằng đơn đã xác nhận**: đó chỉ là dữ liệu đầu vào, không phải nguồn sự thật. Nếu client không cần gửi trạng thái, có thể loại field này khỏi DTO và đọc trực tiếp từ Order.

Điểm đáng học là việc mô hình hóa lại chuỗi giúp **làm rõ hợp đồng**, đồng thời bộc lộ các kiểm tra nghiệp vụ mà kiểu dữ liệu đơn thuần không thể giải quyết.

## 8. Chọn kỹ thuật refactoring phù hợp

| Dấu hiệu được kiểm chứng | Hướng cải thiện có thể phù hợp | Rủi ro khi áp dụng máy móc |
| --- | --- | --- |
| Chuỗi tiền bị parse và cộng ở nhiều nơi | **Replace Primitive with Object**, dùng kiểu tiền và chính sách làm tròn đúng | Tạo một Money chung nhưng quên tiền tệ hoặc biểu diễn sai đơn vị |
| Nhiều ID cùng kiểu string dễ truyền nhầm | **Branded types**, value object hoặc kiểu ID chuyên biệt với parser | Đặt regex tùy tiện làm từ chối ID hợp lệ; tưởng ép kiểu là xác thực runtime |
| Các thành phần địa chỉ luôn đi cùng nhau | **Introduce Parameter Object**, **Extract Class** hoặc kiểu value object | Cố ép mọi địa chỉ thế giới vào một cấu trúc cứng, mất dữ liệu nhập tự do |
| Trạng thái nhập tùy ý bằng chuỗi | Union/enum với parser và **Encapsulate Field** | Chỉ đổi kiểu nhưng vẫn cho caller gán trực tiếp, bỏ qua vòng đời |
| Nhiều nơi có logic kiểm tra cùng giá trị | Tập trung **nguồn sở hữu quy tắc**, chuyển phương thức đến nơi phù hợp | Gom các quy tắc giống cú pháp nhưng thuộc nghiệp vụ độc lập |
| Hàm nhận nhiều string cùng loại | **Introduce Parameter Object** hoặc tách trách nhiệm khi cần | Dồn mọi tham số vào một túi dữ liệu không có bất biến hay ý nghĩa |

Một chiến lược hợp lý thường bắt đầu từ **ranh giới nhập liệu** rồi mới tiến sâu vào domain. Ví dụ, thay vì cùng lúc đổi mọi field trong hệ thống, trước hết tạo **OrderId** và parser tại API, chuyển một use case có test sang dùng kiểu mới, sau đó mở rộng sang các caller liên quan. Cách làm từng bước giảm nguy cơ đứt hợp đồng.

### 8.1. Tên gọi và trách nhiệm phải đi cùng nhau

Một class **Money** chỉ chứa một field string công khai mà mọi caller vẫn tự parse, cộng, làm tròn không giải quyết Primitive Obsession. Tương tự, class **Address** chỉ bọc string nhưng mọi người vẫn dùng **split(",")** ở bên ngoài gần như không thêm giá trị.

**Value object** thực sự có ích khi nó mang **ngữ nghĩa giá trị**, phép toán hợp lệ, bất biến hoặc quy tắc kiểm tra. Không bắt buộc phải dùng class: **readonly record**, union type, branded type, constructor/factory và các hàm thuần có hợp đồng rõ cũng có thể đạt mục tiêu.

### 8.2. Ranh giới giữa kiểu dữ liệu và chủ sở hữu trạng thái

Một **OrderStatus** là kiểu phân loại trạng thái; chính **Order** hoặc thành phần sở hữu vòng đời mới có trách nhiệm quyết định chuyển tiếp. Nếu chỉ tạo enum rồi cho mọi controller, batch job và repository sửa trạng thái trực tiếp, nguy cơ **Shotgun Surgery** và bất biến bị vi phạm vẫn còn.

Ở chiều ngược lại, một **Money** thường mang ý nghĩa **giá trị** và có thể được tạo bất biến, không cần có vòng đời như một entity. Chọn mô hình theo tính chất của khái niệm, không ép mọi thứ vào một cấu trúc đối tượng giống nhau.

## 9. Kiểm chứng bằng test và dữ liệu thay đổi

### 9.1. Test giá trị hợp lệ và không hợp lệ tại biên

Ví dụ với những parser ở trên:

~~~ts
import assert from "node:assert/strict";

assert.equal(
  UsdAmount.fromDecimalString("12.3").toDecimalString(),
  "12.30"
);
assert.equal(
  UsdAmount.fromDecimalString("0.10")
    .add(UsdAmount.fromDecimalString("0.20"))
    .toDecimalString(),
  "0.30"
);
assert.throws(
  () => UsdAmount.fromDecimalString("12,30"),
  /INVALID_USD_AMOUNT/
);
assert.throws(
  () => UsdAmount.fromDecimalString("12.345"),
  /INVALID_USD_AMOUNT/
);

assert.equal(parseOrderId("ORD-A1B2C3"), "ORD-A1B2C3");
assert.throws(
  () => parseOrderId("CUS-A1B2C3"),
  /INVALID_ORDER_ID/
);
assert.throws(
  () => parseOrderStatus("shippd"),
  /INVALID_ORDER_STATUS/
);
~~~

Test chỉ chứng minh các trường hợp được nêu. Với **Money**, cần thêm giới hạn số, số âm (nếu cho phép), chuyển đổi ngoại tệ, chia và phân bổ. Với **ID**, phải kiểm tra hợp đồng ID thật và tình huống không tồn tại hoặc không có quyền truy cập. Với **Address**, cần kiểm tra địa chỉ quốc tế, Unicode, vùng hỗ trợ, dữ liệu bưu chính và hành vi bảo toàn văn bản người dùng nhập khi cần.

### 9.2. Test quy tắc trạng thái tại domain

~~~ts
const order = new Order();
assert.throws(() => order.ship(), /CANNOT_SHIP/);
order.confirm();
order.ship();
assert.equal(order.status, "shipped");
assert.throws(() => order.cancel(), /CANNOT_CANCEL/);
~~~

Ví dụ này cho thấy unit test phải bảo vệ **chuyển trạng thái**, không chỉ kiểm tra enum có đủ nhãn hay không. Ở hệ thống thực, cần test với dữ liệu được khôi phục từ database, request đồng thời và hành vi của adapter nếu trạng thái nằm trong giao dịch phân tán.

### 9.3. Chọn số liệu hỗ trợ đúng câu hỏi

| Bằng chứng | Câu hỏi cần trả lời | Giới hạn |
| --- | --- | --- |
| Số tham số primitive đồng kiểu | Có nguy cơ truyền nhầm vai trò, đặc biệt ở hàm nhiều đối số? | Một vài string có vai trò rõ trong hàm cục bộ chưa phải vấn đề |
| Số nơi tự parse/format cùng giá trị | Quy tắc có bị sao chép và dễ lệch nhau không? | Cần phân biệt cùng chính sách với các hợp đồng độc lập |
| Số lỗi sai đơn vị, sai trạng thái hoặc sai ID | Primitive Obsession có gây chi phí thực không? | Các lỗi còn có nguyên nhân khác ngoài kiểu dữ liệu |
| Lịch sử PR/commit thay đổi cùng nhau | Một quyết định về tiền, ID hay trạng thái có phân tán qua module không? | Một commit có thể gom nhiều lý do thay đổi |
| Khả năng test riêng parser/value object | Hợp đồng có rõ và được bảo vệ ở biên không? | Test parser không thay thế kiểm thử nghiệp vụ và tích hợp |
| Thời gian review, điều tra và sửa lỗi | Mô hình mới giúp người đọc hiểu ý nghĩa nhanh hơn không? | Phụ thuộc kinh nghiệm đội và quy mô thay đổi |

Các số đo như **số lớp mới**, **số dòng giảm** hay **tỷ lệ primitive** chỉ là đầu mối. Việc thêm nhiều wrapper có thể làm thiết kế phức tạp hơn, ngay cả khi tỷ lệ string trong domain đã giảm.

## 10. Liên hệ Primitive Obsession với các code smell khác

| Smell | Mối liên hệ có thể quan sát | Hướng điều tra |
| --- | --- | --- |
| **Long Method** | Một phương thức liên tục parse tiền, tách địa chỉ, so sánh trạng thái và xử lý chính sách | Các bước nào là quy tắc riêng cần tên và hợp đồng? |
| **Large Class** | Một lớp vừa chứa nhiều chuỗi trạng thái, ID, tiền và logic kiểm tra không liên quan | Các nhóm trách nhiệm nào thay đổi độc lập, bất biến nào phải giữ chung? |
| **Duplicate Code** | Regex ID, công thức tiền hoặc chuỗi trạng thái được kiểm tra lặp lại | Có thực sự cùng một hợp đồng không; có thể tập trung parser hoặc policy ở đâu? |
| **Feature Envy** | Dịch vụ ngoài liên tục đọc các field string của đối tượng để tự quyết định hợp lệ | Quy tắc có nên nằm gần value object/entity sở hữu dữ liệu không? |
| **Shotgun Surgery** | Thêm một trạng thái mới phải sửa hàng loạt nhánh so sánh string trong nhiều module | Có thể gom quy tắc chuyển trạng thái hoặc bộ giải mã vào một ranh giới phù hợp không? |

Sự xuất hiện của nhiều string **không tự tạo ra** các smell khác. Chẳng hạn hệ thống tích hợp cần chuyển một JSON chứa nhiều string là hoàn toàn bình thường. Chỉ khi **quy tắc mang ý nghĩa nghiệp vụ** bị rải rác, phụ thuộc sai hoặc khiến sửa một thay đổi phải động tới nhiều nơi không liên quan, mới có cơ sở xem xét cải thiện cấu trúc.

## 11. Trường hợp không nên tạo đối tượng mới

- **Dữ liệu hiển thị hoặc văn bản tự do:** lời nhắn, tiêu đề ngắn, câu mô tả sản phẩm có thể là string đúng ngữ nghĩa.
- **Giá trị cục bộ, không có quy tắc riêng:** một tham số string ngắn trong hàm format duy nhất chưa đủ lý do tạo value object.
- **Hợp đồng truyền tải bắt buộc dùng chuỗi:** JSON, CSV, URL query và các giao thức ngoài thường dùng string; hãy **chuyển đổi ở biên** thay vì áp kiểu domain lên payload thô.
- **Thông tin chưa được xác minh:** cố đặt type Money hoặc ID dựa vào một pattern đoán chừng có thể tạo ra bộ kiểm tra sai và loại dữ liệu hợp lệ.
- **Bọc mà không thêm hợp đồng:** class chỉ chứa **value: string** và setter công khai, không có bất biến, chưa chắc giúp bảo trì.
- **Quá nhiều trừu tượng cho một thao tác:** một ứng dụng nhỏ có thể dùng type alias, union hoặc hàm parser thay vì cả hierarchy class và factory.

Mục tiêu là làm cho **hành vi hợp lệ dễ biểu đạt, hành vi sai khó xảy ra và ý nghĩa dễ hiểu tại điểm sử dụng**. Không có yêu cầu mọi primitive phải biến mất khỏi domain.

## 12. Quy trình refactoring theo bằng chứng

1. **Chọn một lỗi hoặc yêu cầu thay đổi thật.** Ví dụ: hóa đơn sai phần thập phân, nhầm mã đơn với mã khách, sai địa chỉ giao hoặc trạng thái chuyển bất hợp lệ.
2. **Truy tìm đường đi của giá trị.** Ghi rõ nơi nhập liệu, parse, kiểm tra, chuyển đổi, tính toán, lưu trữ và hiển thị. Tìm nơi quyết định chính sách.
3. **Định nghĩa hợp đồng nghiệp vụ.** Với tiền: đơn vị, tiền tệ, số chữ số thập phân, làm tròn. Với ID: loại ID và format được bảo đảm. Với địa chỉ: những field thực sự cần. Với trạng thái: tập giá trị và các chuyển tiếp.
4. **Phân biệt thay đổi cấu trúc và thay đổi hành vi.** Việc chuyển string sang value object phải giữ quy tắc hiện tại nếu là refactoring thuần. Thay format API, cấm trạng thái trước đây hợp lệ hoặc đổi phép làm tròn là thay đổi hợp đồng cần quyết định riêng.
5. **Bổ sung test ở ranh giới thích hợp.** Dùng characterization test nếu hệ thống cũ có hành vi chưa rõ; unit test cho parser/value object; integration test cho API, database và hệ thống ngoài.
6. **Thực hiện một bước nhỏ.** Đưa parser vào một nơi, tạo kiểu chuyên biệt, đổi một use case sang kiểu mới, rồi giảm dần các phép parse trùng lặp. Dùng adapter/mapping để giữ tương thích nếu cần.
7. **Kiểm tra sau refactoring.** Các caller còn truyền nhầm ID không? Có hai nguồn sự thật trạng thái không? Các serializer và consumer còn đọc đúng tiền và địa chỉ không? Các test quan trọng đều đạt không?
8. **Đo lại trên yêu cầu thực.** So sánh số nơi phải sửa, lỗi phát sinh, công review và khả năng xác định nơi sở hữu quy tắc. Chỉ mở rộng mô hình khi có lợi ích rõ.

### Tình huống cần chú ý khi triển khai

Nếu dữ liệu trong database trước đây là **"12,30"** theo locale, chuyển parser sang dạng **"12.30"** có thể làm dữ liệu cũ không đọc được. Nếu cột trạng thái chứa những giá trị lịch sử như **"paid"** và **"payment_completed"**, thay enum mà không migration sẽ làm hệ thống lỗi khi nạp. Nếu một địa chỉ được lưu thành một chuỗi tự do, việc tự tách thành city/country có thể làm mất thông tin mà người dùng đã nhập.

Do đó, ngoài test đơn vị, cần có **mẫu dữ liệu cũ đại diện, kế hoạch tương thích, quy tắc chuyển đổi và khả năng phát hiện bản ghi không phù hợp**. Đừng tự sửa hoặc loại bỏ dữ liệu lịch sử chỉ để thỏa mãn kiểu mới.

## 13. Bài tập tình huống và lời giải gợi ý

### Bài 1. Hai số tiền đều là string

~~~ts
function issueRefund(amount: string, currency: string): void {
  // ...
}
~~~

**Câu hỏi:** Nên lập tức tạo class Money không?

**Gợi ý:** Chưa đủ dữ kiện. Cần biết những nơi sử dụng, tiền có được cộng/trừ/chia không, định dạng số, loại tiền hỗ trợ và hệ thống cần bảo đảm gì. Nếu logic hoàn tiền đã có nhiều phép toán hoặc nhiều nơi tự kiểm tra tiền tệ, một Money value object là ứng viên tốt. Nếu hàm chỉ chuyển tiếp payload đến API ngoài, parser ở biên và dữ liệu truyền tải có thể là đủ.

### Bài 2. Mã định danh có cùng hình dạng

~~~ts
function linkInvoice(orderId: string, invoiceId: string): void {
  // ...
}
~~~

**Câu hỏi:** Việc đổi thứ tự đối số có được TypeScript phát hiện không?

**Gợi ý:** Không, nếu cả hai là string. Có thể dùng **OrderId** và **InvoiceId** chuyên biệt; xác thực khi nhận từ API/database. Nếu cần, tạo object tham số chứa hai field có tên để tránh nhầm vị trí. Tuy vậy, kiểu ID không xác minh đơn hoặc hóa đơn tồn tại hay chúng thuộc cùng khách hàng.

### Bài 3. Địa chỉ chỉ có một dòng

Hệ thống lưu địa chỉ nhận hàng vào field **addressText**, nhưng nghiệp vụ mới cần xác định quốc gia để chọn hãng vận chuyển.

**Gợi ý:** Không nên viết chung một hàm **split(",")** cho mọi địa chỉ. Cần xác định dữ liệu mới có yêu cầu nhập countryCode riêng hay dùng dịch vụ chuẩn hóa; giữ nguyên bản địa chỉ đã lưu để tránh mất thông tin. Có thể tạo **PostalAddress** làm hợp đồng cho các đơn mới và có chiến lược xử lý bản ghi cũ chưa đủ field.

### Bài 4. Trạng thái đúng chính tả vẫn có thể sai

Một đơn ở trạng thái **draft** được ghi thẳng thành **shipped**. Kiểu **OrderStatus** đã khai báo đủ bốn nhãn hợp lệ.

**Gợi ý:** Union/enum chỉ đảm bảo giá trị thuộc một tập được chấp nhận; nó không kiểm chứng **chuyển tiếp**. Cần có API của Order hoặc state machine giới hạn trạng thái trước/sau, kèm test tình huống bị cấm. Với trạng thái từ client, phải lấy nguồn sự thật đáng tin từ hệ thống.

### Bài 5. Khi Primitive Obsession dẫn tới Shotgun Surgery

Thêm trạng thái **refunded** đòi sửa sáu file so sánh trực tiếp với **"paid"**, **"pending"**, **"failed"**; hai file lại gọi trạng thái hoàn tiền bằng chuỗi khác.

**Gợi ý:** Xác định trạng thái này thuộc **Payment** hay **Order**, kiểm tra các luồng hợp lệ trước khi thêm nhãn. Có thể tập trung tập trạng thái, parser và logic chuyển tiếp vào chủ sở hữu phù hợp. Những adapter báo cáo, lưu trữ, test và tài liệu vẫn có thể cần cập nhật một cách chính đáng; số file thay đổi tự nó chưa chứng minh thiết kế sai.

## 14. Ghi nhớ

**Primitive Obsession không có nghĩa là cấm dùng string.** Một chuỗi thô có thể rất phù hợp ở biên giao tiếp hoặc cho văn bản tự do. Smell xuất hiện khi chương trình liên tục phải **suy đoán và tái triển khai ngữ nghĩa** của tiền, mã định danh, địa chỉ và trạng thái từ những chuỗi không có hợp đồng rõ.

Tiền cần đơn vị, tiền tệ và phép toán chính xác; ID cần phân biệt vai trò và ranh giới kiểm tra; địa chỉ cần cấu trúc phù hợp nhu cầu quốc tế và khả năng bảo toàn dữ liệu; trạng thái cần cả tập giá trị lẫn quy tắc vòng đời. Hãy chọn **value object, type alias chuyên biệt, parser, parameter object hoặc API chuyển trạng thái** theo trách nhiệm thực tế, rồi kiểm chứng bằng test và các lần thay đổi. Cải thiện thiết kế nhằm **giảm nhầm lẫn và chi phí bảo trì**, không phải tối đa hóa số lượng kiểu và lớp mới.
