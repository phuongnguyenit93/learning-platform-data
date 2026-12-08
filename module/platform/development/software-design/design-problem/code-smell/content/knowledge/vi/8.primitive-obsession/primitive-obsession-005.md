# Nhận diện mã kiểu và quy tắc kiểm tra giá trị rải rác

Một ứng dụng bán hàng nhận mã phương thức giao hàng dưới dạng chuỗi **ST**, **EX**, **PU**. Tầng API kiểm tra mã hợp lệ, tác vụ nhập dữ liệu có một danh sách mã riêng, bộ tính phí dùng chuỗi điều kiện để áp dụng mức giá, còn giao diện lại tự suy ra tên hiển thị. Ở nơi khác, các luồng tạo đơn cùng kiểm tra **số lượng sản phẩm phải là số nguyên dương**, nhưng mỗi nơi diễn đạt theo một cách. Hệ thống có thể vẫn hoạt động trong những tình huống thông thường, song chỉ cần thêm một phương thức giao hàng hoặc nhận một giá trị biên là các luồng bắt đầu lệch nhau.

Những biểu hiện này gợi ý **Primitive Obsession (ám ảnh kiểu nguyên thủy)**: các khái niệm và quy tắc nghiệp vụ quan trọng bị biểu diễn chủ yếu bằng **string**, **number**, **boolean** hoặc những mã không có ràng buộc rõ, khiến ý nghĩa phải được suy đoán và kiểm tra ở nhiều nơi.

Bài học thuộc chương **Ám ảnh kiểu nguyên thủy** tập trung vào hai biểu hiện cụ thể:

- **Mã kiểu (type code)**: một chuỗi, số hoặc cờ dùng để phân biệt các trường hợp nghiệp vụ, đi kèm nhiều nhánh điều kiện theo giá trị mã.
- **Quy tắc kiểm tra giá trị rải rác (scattered validation)**: cùng một bất biến được lặp lại ở nhiều điểm xử lý và có nguy cơ khác nhau về ngưỡng, định dạng hoặc cách báo lỗi.

Cả hai là **tín hiệu cần điều tra**, chưa đủ để khẳng định phải tạo lớp mới. Ta cần xác minh ngữ cảnh, đặc tả, test, lịch sử thay đổi và phạm vi trách nhiệm rồi mới chọn refactoring thích hợp.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **giá trị nguyên thủy hợp lý** với mã kiểu hoặc quy tắc nghiệp vụ đang bị thiếu mô hình biểu diễn.
2. Phát hiện rủi ro của các mã **magic string/magic number**, các cờ boolean phối hợp và các nhánh kiểm tra giống nhau ở nhiều nơi.
3. Xác minh quy tắc nào cần **một nguồn sở hữu**, quy tắc nào thực chất khác nhau theo ngữ cảnh.
4. Áp dụng **enum/union type**, **value object**, **factory có validation**, **policy** hoặc **discriminated union** khi có lợi.
5. Viết kiểm thử biên, kiểm thử đồng nhất giữa các luồng và thực hiện refactoring từng bước mà không âm thầm thay đổi hành vi.

## 1. Primitive Obsession là vấn đề về ý nghĩa, không chỉ về kiểu dữ liệu

Kiểu nguyên thủy không phải điều xấu. Một chỉ số vòng lặp dùng **number**, một chuỗi để dựng thông điệp, hay giá trị boolean nội bộ đơn giản có thể là lựa chọn đúng. Smell xuất hiện khi **khái niệm nghiệp vụ có ý nghĩa riêng** liên tục bị xử lý như giá trị thô và buộc mọi caller tự ghi nhớ các quy tắc của nó.

Ví dụ:

~~~typescript
function chargeShipping(methodCode: string, amountVnd: number): number {
  // methodCode phải nằm trong danh sách nào?
  // amountVnd có được âm hay có phần thập phân không?
  // Những điều kiện này do ai chịu trách nhiệm?
  return 0;
}
~~~

Chữ ký trên không nói rõ phạm vi mã cho phép, đơn vị và bất biến của số tiền. Không thể kết luận nó sai chỉ từ hai tham số; nhưng nếu các luồng gọi đều phải tự kiểm tra chuỗi và số tiền theo cùng quy tắc, đó là bằng chứng mạnh hơn.

| Dạng biểu hiện | Ví dụ | Câu hỏi chẩn đoán |
| --- | --- | --- |
| **Magic string** | **ST**, **EX**, **PU** trong nhiều phép so sánh | Có một tập giá trị được xác nhận và thay đổi có kiểm soát không? |
| **Magic number** | Ngưỡng **100**, phí **30_000**, trạng thái **2** | Số này đại diện một quy tắc hay chỉ là giá trị kỹ thuật? Đơn vị là gì? |
| **Boolean flags** | **isExpress**, **isPickup**, **requiresSignature** | Có tổ hợp cờ vô nghĩa hoặc mâu thuẫn nhau không? |
| **Validation lặp** | Kiểm tra số lượng nguyên dương ở API, job và domain | Những nơi này cùng bảo vệ một bất biến hay có yêu cầu khác nhau? |
| **Stringly typed API** | Truyền **orderId**, **customerId** đều là string | Có thể truyền nhầm loại ID mà compiler không phát hiện không? |
| **Các switch theo mã** | Mỗi module đều switch theo một mã trạng thái | Có đang nhân bản cùng một quyết định nghiệp vụ không? |

**Phân biệt quan trọng:** một đoạn switch theo mã kiểu **không tự động là sai**. Với một tập trường hợp nhỏ, đóng và được kiểm soát, switch có kiểm tra đầy đủ có thể rõ hơn tạo nhiều lớp. Chỉ khi quy tắc, bất biến hoặc logic chung bị phân tán làm việc thay đổi tốn kém, mới có cơ sở chỉnh lại mô hình.

## 2. Nhận diện “mã kiểu”: kiểu kỹ thuật và loại nghiệp vụ khác nhau

Trong bài này, **mã kiểu** là một giá trị dữ liệu cho biết bản ghi, hành động hoặc trường hợp thuộc loại nghiệp vụ nào. Nó không phải từ khóa **type** của TypeScript.

Ví dụ hệ thống vận chuyển có ba phương thức:

| Mã nhận từ hệ thống ngoài | Ý nghĩa nghiệp vụ | Phí minh họa |
| --- | --- | --- |
| **ST** | Giao hàng tiêu chuẩn | 30.000 VND |
| **EX** | Giao hàng nhanh | 65.000 VND |
| **PU** | Nhận tại điểm lấy hàng | 0 VND |

Đây là giả định dùng trong bài, không phải bảng giá của sản phẩm thực tế. Mỗi mã là một **giá trị đầu vào theo hợp đồng**, nhưng khi dùng string trực tiếp trong toàn hệ thống, các module có thể không còn thống nhất về danh sách mã.

### 2.1. Hiện trạng có mùi: mỗi nơi hiểu một bộ mã

~~~typescript
function shippingFeeVnd(code: string): number {
  if (code === "ST") return 30_000;
  if (code === "EX") return 65_000;
  return 0;
}

function isValidShippingMethodAtApi(code: string): boolean {
  return code === "ST" || code === "EX" || code === "PU";
}

function isValidShippingMethodAtImporter(code: string): boolean {
  return code === "ST" || code === "EX";
}
~~~

Ở đoạn code này:

- **API** chấp nhận cả ba mã.
- **Importer** không chấp nhận **PU**, dù đặc tả cho phép.
- **Bộ tính phí** trả **0** cho bất kỳ mã nào không phải ST/EX, kể cả mã nhập sai như **XP**.

Nếu một lỗi nhập mã **XP** dẫn đến tính phí 0, hành vi là sai nghiệp vụ, không chỉ là vấn đề đặt tên. Nếu thêm mã mới, các nơi cần cập nhật danh sách thủ công và có thể bỏ sót.

Ta quan sát được **ba nơi hiểu cùng một tập mã theo cách khác nhau**. Đây là bằng chứng cụ thể để điều tra Primitive Obsession, Duplicate Code và khả năng Shotgun Surgery, chứ không chỉ là nhận xét rằng có nhiều chuỗi.

### 2.2. Những câu hỏi cần hỏi trước khi sửa

1. Ba luồng có thực sự dùng **cùng một danh mục phương thức giao hàng** không, hay importer có hợp đồng giới hạn mã riêng?
2. Phí 0 khi mã không nhận diện là quy tắc được xác nhận hay chỉ là giá trị mặc định nguy hiểm?
3. Có hệ thống ngoài nào đang gửi thêm mã hợp lệ chưa được nội bộ hỗ trợ không?
4. Việc thêm phương thức mới đã từng gây lỗi lệch giữa API, UI, job hay chưa?
5. Danh mục này được sở hữu bởi nhóm/chính sách nào, và các luồng triển khai có dùng chung được không?

Nếu importer **có chủ đích** chỉ hỗ trợ ST/EX, cần đặt tên và hợp đồng như **supportedImportShippingMethods** riêng, không ép importer chấp nhận PU. Ngược lại, nếu danh mục phải thống nhất, các danh sách rải rác là vấn đề bảo trì thực sự.

## 3. Bước nhỏ nhất: định nghĩa tập mã có kiểm soát và xác thực tại ranh giới

Trong TypeScript, với tập mã nhỏ, ổn định, một **literal union** có thể đủ để biểu diễn khái niệm:

~~~typescript
type ShippingMethodCode = "ST" | "EX" | "PU";

function parseShippingMethodCode(
  input: unknown
): ShippingMethodCode | null {
  switch (input) {
    case "ST":
    case "EX":
    case "PU":
      return input;
    default:
      return null;
  }
}
~~~

Ở ví dụ này, **parseShippingMethodCode** nhận **unknown**, vì dữ liệu từ HTTP/CSV/JSON chưa đáng tin. Khi hợp lệ, giá trị mới được dùng như **ShippingMethodCode**; khi sai, caller nhận **null** và xử lý lỗi theo hợp đồng.

~~~typescript
function requireShippingMethod(
  rawMethod: unknown
): ShippingMethodCode {
  const code = parseShippingMethodCode(rawMethod);

  if (code === null) {
    throw new Error("Unsupported shipping method");
  }

  return code;
}

const method = requireShippingMethod(externalPayload.method);
// method có kiểu ShippingMethodCode trong phần xử lý tiếp theo.
~~~

**externalPayload** là dữ liệu giả định lấy từ ranh giới tích hợp. Ví dụ minh họa việc xác thực dữ liệu; trong API thật, loại lỗi và phản hồi HTTP phải được ánh xạ theo hợp đồng.

### 3.1. Union type không tự xác thực giá trị runtime

~~~typescript
// Không an toàn: ép kiểu che dữ liệu chưa được kiểm chứng.
const unsafeCode = rawCode as ShippingMethodCode;
~~~

Một ép kiểu như trên có thể biến **XP** thành giá trị được TypeScript *tin là* hợp lệ, dù runtime không thay đổi. Cũng vậy, dữ liệu deserialization có thể đi qua các ranh giới mà compiler không kiểm soát.

**Nguyên tắc:** định nghĩa **kiểu tĩnh** để hạn chế lỗi trong mã đã được kiểm tra; dùng **validation runtime** tại ranh giới không đáng tin. Không đánh đồng một union type hay enum với bộ xác thực đầu vào.

### 3.2. Quyết định theo mã phải xử lý đủ trường hợp

Sau khi đầu vào được xác thực, dùng switch có kiểm tra tính đầy đủ:

~~~typescript
function assertNever(value: never): never {
  throw new Error("Unexpected shipping method: " + String(value));
}

function shippingFeeForMethodVnd(
  method: ShippingMethodCode
): number {
  switch (method) {
    case "ST":
      return 30_000;
    case "EX":
      return 65_000;
    case "PU":
      return 0;
    default:
      return assertNever(method);
  }
}
~~~

Khi thêm một thành viên mới vào **ShippingMethodCode**, kiểu **never** ở nhánh cuối giúp công cụ kiểm tra kiểu phát hiện phần chưa được xử lý, nếu quy trình kiểm tra TypeScript được chạy và không bỏ qua lỗi. Đây là cải thiện so với **return 0** cho mã không biết.

**Giới hạn:** nếu phí phụ thuộc khoảng cách, khu vực, khối lượng hay thời điểm, hàm thực tế phải nhận dữ liệu cần thiết hoặc ủy quyền chính sách phù hợp. Ví dụ phí cố định chỉ nhằm minh họa cách kiểm soát tập mã. Thêm một mã phương thức mới cũng có thể yêu cầu kiểm tra cả những quy tắc khác ngoài phí.

## 4. Không phải mọi switch cùng mã đều cần gộp thành một khối

Giả sử ba module đọc **ShippingMethodCode**:

- Module tính phí quyết định số tiền vận chuyển.
- Module lập kế hoạch giao quyết định ngày giao dự kiến.
- Module trình bày quyết định nhãn hiển thị theo ngôn ngữ người dùng.

Cả ba có thể switch theo cùng tập mã, nhưng **chúng không sở hữu cùng một quyết định**. Đưa toàn bộ phí, kế hoạch giao và nhãn UI vào một **ShippingMethodUtils** khổng lồ chỉ để giảm số switch có thể làm ranh giới trách nhiệm tệ hơn.

Cần phân biệt hai loại lặp:

| Quan sát | Diễn giải hợp lý |
| --- | --- |
| API và importer đều kiểm tra **mã có thuộc danh mục được hỗ trợ** nhưng dùng hai danh sách tự viết. | Có thể cần một parser hoặc hợp đồng mã chuẩn chung, nếu phạm vi hỗ trợ thật sự giống nhau. |
| FeePolicy và DeliveryPlanner cùng rẽ nhánh theo cùng mã nhưng quyết định hai vấn đề độc lập. | Hai trách nhiệm khác nhau có thể nằm đúng chỗ, dù cùng dùng type code. |
| API, job và UI cùng tự áp dụng **cùng mức phí** bằng các if/switch riêng. | Có khả năng nhân bản chính sách phí; cần một chủ sở hữu hoặc kết quả phí được phân phối đúng hợp đồng. |
| Chữ ký phương thức nhận nhiều cờ khiến xuất hiện tổ hợp vô nghĩa. | Xem xét mô hình dữ liệu biểu diễn đúng các biến thể hợp lệ. |

Một **nguồn sở hữu quy tắc** không nhất thiết là một lớp duy nhất chứa tất cả xử lý. Thiết kế tốt là các thành phần có trách nhiệm rõ, dữ liệu đầu vào được kiểm chứng và các quyết định cần thống nhất thì thật sự nhất quán.

## 5. Khi mã kiểu đi kèm dữ liệu khác nhau, cân nhắc discriminated union

Giả sử đơn giao tận nhà cần **địa chỉ giao**, còn đơn nhận tại điểm lấy hàng cần **mã điểm nhận**. Mô hình dùng nhiều primitive và cờ có thể cho phép trạng thái mâu thuẫn:

~~~typescript
type DeliverySelectionLoose = {
  isPickup: boolean;
  isExpress: boolean;
  addressId?: string;
  pickupPointId?: string;
};
~~~

Đối tượng này có thể có **isPickup = true** nhưng thiếu **pickupPointId**, hoặc cùng lúc có điểm nhận và địa chỉ giao dù chỉ một loại được chấp nhận. Phần mềm phải liên tục kiểm tra những tổ hợp trạng thái không hợp lệ.

Một mô hình biểu diễn biến thể rõ hơn:

~~~typescript
type DeliverySelection =
  | {
      kind: "HOME";
      speed: "STANDARD" | "EXPRESS";
      addressId: string;
    }
  | {
      kind: "PICKUP";
      pickupPointId: string;
    };

function destinationLabel(selection: DeliverySelection): string {
  switch (selection.kind) {
    case "HOME":
      return "Địa chỉ " + selection.addressId;
    case "PICKUP":
      return "Điểm nhận " + selection.pickupPointId;
    default:
      return assertNever(selection);
  }
}
~~~

Ở đây **kind** vẫn là một mã phân biệt kiểu, nhưng nó **có chủ đích** và được hệ thống kiểu dùng để ràng buộc những trường có thể tồn tại. Không phải mọi type code đều là smell; một **discriminant** có thể là giải pháp tốt để thể hiện các trạng thái hợp lệ.

**Giới hạn runtime:** nếu dữ liệu đến từ JSON, vẫn phải xác thực toàn bộ payload, chẳng hạn **kind = "HOME"** phải có địa chỉ không rỗng và tốc độ hợp lệ. Union type chỉ mô tả hợp đồng ở thời gian biên dịch; nó không tự làm sạch dữ liệu từ bên ngoài.

### Khi nào cân nhắc polymorphism?

Nếu mỗi biến thể có nhiều hành vi phức tạp, thay đổi độc lập và một chuỗi điều kiện theo mã lặp trong nhiều thuật toán cùng mục đích, có thể cân nhắc các đối tượng chiến lược/polymorphism. Nhưng với ba trường hợp nhỏ, một switch đầy đủ thường đơn giản, dễ review và ít lớp phụ. **Replace Type Code with State/Strategy/Polymorphism** là một lựa chọn theo nhu cầu, không phải đích đến bắt buộc.

## 6. Biểu hiện thứ hai: cùng quy tắc kiểm tra giá trị nằm ở nhiều nơi

Xét quy tắc nghiệp vụ: **số lượng một dòng hàng phải là số nguyên an toàn và lớn hơn 0**. API tạo đơn, tác vụ nhập dữ liệu và một luồng nội bộ đều cần số lượng hợp lệ.

Mã ban đầu:

~~~typescript
function canAcceptQuantityFromApi(qty: number): boolean {
  return Number.isInteger(qty) && qty > 0;
}

function canAcceptQuantityFromImporter(qty: number): boolean {
  return qty > 0;
}

function canAcceptQuantityForOrder(qty: number): boolean {
  return Number.isSafeInteger(qty) && qty >= 1;
}
~~~

Ba hàm trông gần giống nhưng không tương đương:

- API dùng **Number.isInteger**, có thể chấp nhận số nguyên vượt phạm vi an toàn.
- Importer chỉ kiểm tra lớn hơn 0, có thể chấp nhận **1.5**.
- Chính sách dòng hàng dùng **Number.isSafeInteger** và giá trị tối thiểu 1.

Với quy tắc đã nêu, chỉ hàm cuối diễn đạt đầy đủ điều kiện. Nếu các luồng thật sự cùng tạo **OrderLineQuantity** và yêu cầu chung, logic rải rác gây nguy cơ dữ liệu không hợp lệ đi qua một số đường vào.

### 6.1. Tách “kiểm tra định dạng đầu vào” và “bất biến nghiệp vụ”

Chúng có thể liên quan nhưng không đồng nhất:

1. **Kiểm tra dữ liệu đầu vào:** chuỗi CSV có chuyển được thành số không, JSON có đúng kiểu không, trường có thiếu không?
2. **Bất biến của giá trị nghiệp vụ:** số lượng đơn hàng là số nguyên an toàn dương, tiền không âm, khoảng thời gian có mốc đầu trước mốc cuối?
3. **Quy tắc theo ngữ cảnh:** số lượng có vượt tồn kho hiện tại, giới hạn theo khách hàng, hoặc hạn mức chiến dịch không?

Quy tắc **số lượng phải dương** có thể là bất biến xuyên mọi đơn hàng. Quy tắc **không vượt tồn kho hiện có** phụ thuộc trạng thái thay đổi theo thời gian, thường thuộc nghiệp vụ đặt hàng/giữ hàng ở thời điểm thực thi. Dồn cả hai vào một bộ parser số lượng có thể trộn trách nhiệm và tạo lỗi đồng thời.

## 7. Gói bất biến có ý nghĩa vào value object hoặc factory

Một lựa chọn là tạo cấu trúc có tên **OrderQuantity** và một nơi xác thực giá trị khi khởi tạo:

~~~typescript
type OrderQuantity = Readonly<{
  units: number;
}>;

function createOrderQuantity(units: number): OrderQuantity {
  if (!Number.isSafeInteger(units) || units <= 0) {
    throw new Error("Order quantity must be a positive safe integer");
  }

  return Object.freeze({ units });
}
~~~

Thay vì mọi nơi tự kiểm tra, luồng tạo đơn có thể chuyển dữ liệu đầu vào thành **OrderQuantity** rồi dùng giá trị đã được xác thực:

~~~typescript
function parseQuantityFromCsv(raw: string): OrderQuantity {
  const text = raw.trim();

  // Chỉ nhận chữ số thập phân không dấu trong định dạng CSV giả định.
  if (!/^[0-9]+$/.test(text)) {
    throw new Error("Invalid quantity format");
  }

  return createOrderQuantity(Number(text));
}

const quantity = parseQuantityFromCsv("12");
console.log(quantity.units); // 12
~~~

Hàm **parseQuantityFromCsv** giải quyết định dạng ở ranh giới CSV; **createOrderQuantity** bảo vệ bất biến của khái niệm số lượng. Hai hàm có trách nhiệm khác nhau và có thể được test độc lập.

**Giới hạn cần hiểu rõ:** TypeScript sử dụng kiểu cấu trúc, nên bên ngoài vẫn có thể tạo object **{ units: 0 }** rồi gán vào **OrderQuantity** nếu không áp đặt rào cản mạnh hơn. **Readonly** là bảo vệ ở mức kiểm tra kiểu; **Object.freeze** bảo vệ việc sửa object được trả về ở runtime, nhưng không ngăn người khác tạo object giả. Nếu bất biến phải được cưỡng chế nghiêm ngặt trong toàn bộ mã, cân nhắc lớp có constructor private, branded type với factory hoặc mô hình ranh giới thích hợp, cùng kiểm tra runtime tại điểm dữ liệu vào.

### 7.1. Kiểm tra tồn kho không nên trộn vào factory của số lượng

~~~typescript
function canReserve(
  requested: OrderQuantity,
  availableUnits: number
): boolean {
  return requested.units <= availableUnits;
}
~~~

**canReserve** phụ thuộc dữ liệu tồn kho hiện hành. Tại lúc thực thi lệnh đặt hàng, cần bảo vệ tính nhất quán giữa kiểm tra và cập nhật tồn kho; một phép so sánh trên dữ liệu cũ không đủ bảo đảm việc giữ hàng thành công khi có nhiều yêu cầu đồng thời.

Đây là lý do không phải mọi kiểm tra đều nên chuyển vào một **value object**. **Bất biến nội tại** của giá trị và **chính sách dựa trên bối cảnh** cần được đặt đúng nơi sở hữu.

### 7.2. Khi giá trị có nhiều đơn vị hoặc quy tắc tính toán

Giá trị tiền có thể cần mô hình **Money** để biểu diễn số tiền, tiền tệ, làm tròn và phép cộng/trừ hợp lệ. Thời lượng có thể cần **Duration**, thay vì number không nói rõ mili giây hay giây. Mã quốc gia có thể cần một kiểu/validator riêng.

Nhưng đừng tạo một class cho mọi chuỗi hoặc mọi số. Một bộ dữ liệu trung gian chỉ có ba phép tính đơn giản, không có quy tắc hoặc rủi ro hoán đổi, có thể giữ kiểu nguyên thủy. **Khái niệm có bất biến, hành vi và vai trò rõ** là lý do chính đáng để mô hình hóa.

## 8. Quy tắc nào thật sự giống nhau? Tránh gộp validation nhầm ngữ cảnh

Hai màn hình cùng kiểm tra giá trị bằng biểu thức giống nhau không có nghĩa **hai quy tắc có cùng chủ sở hữu**.

Ví dụ:

| Ngữ cảnh | Quy tắc | Có nên gộp? |
| --- | --- | --- |
| Dòng hàng của đơn bán | Quantity phải là số nguyên dương. | Có thể dùng chung một kiểu số lượng nếu đây là bất biến thống nhất. |
| Điều chỉnh tồn kho | Cho phép số âm để biểu diễn giảm tồn. | Không nên ép vào **OrderQuantity** vốn cấm số âm; đây là khái niệm khác. |
| Số lượng đặt trong một chương trình khuyến mãi | Tối đa 5 đơn vị cho mỗi khách. | Đây là chính sách chiến dịch, không phải bất biến phổ quát của Quantity. |
| Số lượng lấy từ CSV | Chấp nhận chuỗi chỉ chứa chữ số và chuyển thành number. | Quy tắc định dạng thuộc adapter nhập CSV, sau đó dùng chung factory miền. |
| Số lượng lấy từ JSON | Giá trị phải có kiểu number theo hợp đồng API. | Định dạng JSON có thể khác CSV, nhưng cùng đưa về giá trị miền hợp lệ. |

Nếu gom kiểm tra giới hạn chương trình khuyến mãi vào **createOrderQuantity**, những luồng không thuộc chương trình có thể bị chặn sai. Nếu đặt kiểm tra số nguyên dương riêng ở mọi adapter, có thể phát sinh sai lệch. Hãy xác định **bất biến chung** và **quy tắc riêng của ca sử dụng** trước khi trích xuất.

### “Một nguồn sự thật” không phải “một hàm khổng lồ”

Quyết định nghiệp vụ có thể được thống nhất qua một **domain policy**, còn adapter vẫn làm kiểm tra định dạng và UI vẫn hiển thị thông báo phù hợp. Các thành phần này không nhất thiết phải nằm trong cùng module triển khai. Điều cần tránh là để mỗi nơi **tự quyết định lại cùng một quy tắc** với khả năng lệch nhau.

Nếu các luồng chạy ở dịch vụ khác nhau, có thể dùng API đánh giá chính sách, hợp đồng phiên bản hoặc thư viện chia sẻ có quy trình phát hành; lựa chọn phụ thuộc yêu cầu nhất quán, độ trễ, khả năng triển khai và chủ sở hữu. Không tự động biến một phép kiểm tra thuần thành lời gọi mạng chỉ để “dùng chung”.

## 9. Kiểm thử để nhận diện sai lệch và giữ hành vi khi refactor

### 9.1. Bảng trường hợp cho mã kiểu

| Đầu vào | Kết quả parser | Kết quả phí sau khi xác thực |
| --- | --- | --- |
| **ST** | Chấp nhận | 30.000 VND |
| **EX** | Chấp nhận | 65.000 VND |
| **PU** | Chấp nhận | 0 VND |
| **XP** | Từ chối | Không được gọi phép tính phí với mã chưa hợp lệ |
| Chuỗi rỗng, **null**, số **2** | Từ chối | Không xử lý như một phương thức hợp lệ |

Test cần kiểm tra cả đầu vào hợp lệ và không hợp lệ. Đặc biệt, việc cho mã lạ mặc định phí 0 có thể che lỗi; sau refactor, hành vi từ chối mã không hợp lệ cần được xác nhận theo hợp đồng, vì đó có thể là **sửa bug** chứ không chỉ đổi cấu trúc.

Ví dụ theo phong cách Jest/Vitest:

~~~typescript
const knownCodes: Array<{
  input: unknown;
  expected: ShippingMethodCode | null;
}> = [
  { input: "ST", expected: "ST" },
  { input: "EX", expected: "EX" },
  { input: "PU", expected: "PU" },
  { input: "XP", expected: null },
  { input: null, expected: null },
  { input: 2, expected: null }
];

for (const testCase of knownCodes) {
  it("parses shipping method " + String(testCase.input), () => {
    expect(parseShippingMethodCode(testCase.input))
      .toBe(testCase.expected);
  });
}
~~~

Đoạn test minh họa giả định dùng runner như Jest/Vitest, với các hàm đã định nghĩa ở phần trước.

### 9.2. Bảng trường hợp cho quy tắc số lượng

| Giá trị đầu vào cho factory | Mong đợi |
| --- | --- |
| **1**, **12** | Tạo OrderQuantity hợp lệ. |
| **0**, **-1** | Từ chối vì không dương. |
| **1.5** | Từ chối vì không nguyên. |
| **NaN**, **Infinity** | Từ chối. |
| Giá trị vượt số nguyên an toàn | Từ chối. |
| Chuỗi **"12"** đưa trực tiếp vào factory | Không hợp lệ về hợp đồng TypeScript; với dữ liệu runtime cần kiểm tra định dạng/type tại adapter. |

Bên cạnh unit test của factory, cần **integration/contract test** cho đường API, import, job và bước chuyển đổi dữ liệu để xác minh mọi luồng cùng áp dụng bất biến đã xác nhận. Một unit test xanh của factory không có nghĩa mọi caller thực sự sử dụng factory.

### 9.3. Test cho các nhánh nhiều trạng thái

Khi dùng discriminated union, bổ sung test cho **đơn giao tận nhà thiếu địa chỉ** và **đơn nhận tại điểm lấy hàng thiếu mã điểm nhận** ở tầng parse/validation. Ở nội bộ, dùng kiểm tra kiểu đầy đủ để phát hiện khi thêm variant mới mà phần xử lý chưa cập nhật.

Nếu thay đổi cấu trúc từ chuỗi thô sang kiểu miền, hãy phân biệt:

- **Refactoring giữ hành vi:** cùng tập mã hợp lệ, cùng kết quả, cùng quy tắc.
- **Sửa lỗi nghiệp vụ có chủ đích:** từ chối một mã trước đây bị âm thầm nhận; thay mức phí; đổi ưu tiên báo lỗi.

Hai loại thay đổi có thể cùng cần thiết nhưng phải được kiểm chứng và review theo mục tiêu riêng.

## 10. Thu thập bằng chứng thay vì đoán từ các chuỗi lặp

Khi gặp Primitive Obsession, có thể bắt đầu từ một giả thuyết: **“quy tắc X có nhiều bản sao có thể lệch”**. Để xác minh, cần nối dấu hiệu trong mã với hậu quả thực tế.

| Bằng chứng | Cách kiểm tra | Giới hạn |
| --- | --- | --- |
| Số vị trí so sánh magic code | Tìm các nhánh theo mã, phân loại theo trách nhiệm. | Nhiều switch có thể thuộc những chính sách khác nhau và là thiết kế hợp lệ. |
| Các điều kiện validation tương tự | So sánh ngưỡng, kiểu, ranh giới và mã lỗi. | Biểu thức giống nhau chưa chắc cùng ngữ cảnh. |
| Lịch sử commit/PR | Xem lần thêm mã mới hoặc đổi quy tắc phải sửa những nơi nào. | File cùng đổi trong một tính năng xuyên tầng chưa chắc có Shotgun Surgery. |
| Lỗi dữ liệu và hồi quy | Tìm trường hợp một luồng nhận, luồng khác từ chối cùng giá trị. | Phải xác nhận các luồng đáng ra có cùng chính sách. |
| Số caller và điểm nhập dữ liệu | Xác định phạm vi ảnh hưởng và nơi cần kiểm tra runtime. | Nhiều caller không tự chứng minh ranh giới sai. |
| Độ khó kiểm thử | Có thể kiểm thử bất biến miền mà không cần mock HTTP/DB không? | Quy trình tích hợp hợp lệ vẫn cần integration test. |
| Thời gian thêm loại mới | Đánh giá thời gian và số vị trí sửa khi có mã mới. | Phụ thuộc tính chất của biến thể mới, không chỉ thiết kế code. |

Không có ngưỡng số lượng magic string hoặc lớp wrapper nào tự động chứng minh một refactoring đáng làm. Một mã loại đơn giản chỉ được đọc một lần có thể không cần kiểu riêng; một bất biến tiền tệ nhân bản ở hai luồng nhạy cảm lại đáng ưu tiên cao.

## 11. Quy trình điều chỉnh từng bước

### Bước 1 — Xác định ý nghĩa và người sở hữu

Liệt kê mã, giá trị hợp lệ, đơn vị, điều kiện biên và điểm dữ liệu đi vào. Xác minh từ ngữ nghiệp vụ: **ST** có nghĩa giao tiêu chuẩn hay một mức dịch vụ trong hệ thống nhà vận chuyển? Quy tắc quantity có áp dụng cho đơn bán, trả hàng và điều chỉnh tồn kho giống nhau không?

### Bước 2 — Tái hiện hành vi và sai lệch

Ghi bảng trường hợp với dữ liệu đại diện; so sánh API, importer, job, UI. Kiểm tra mã chưa biết, giá trị rỗng, giá trị biên và trường hợp nhiều điều kiện sai. Nếu hành vi đã lệch đặc tả, ghi nhận bug trước khi đổi cấu trúc.

### Bước 3 — Bảo vệ hợp đồng hiện tại

Thêm unit test cho parser, value object, policy và test tích hợp các đường vào quan trọng. Với hệ thống cũ thiếu đặc tả, characterization test có thể mô tả hành vi hiện tại, nhưng cần đối chiếu nghiệp vụ để tránh bảo vệ một bug.

### Bước 4 — Tạo một mô hình nhỏ nhất đủ diễn đạt quy tắc

Tùy trường hợp:

- **Literal union/enum:** một tập mã hữu hạn đơn giản.
- **Parser/factory:** chuyển dữ liệu không đáng tin thành giá trị hợp lệ.
- **Value object:** khái niệm có bất biến hoặc hành vi riêng.
- **Discriminated union:** các biến thể có trường dữ liệu hợp lệ khác nhau.
- **Policy/strategy:** quyết định nghiệp vụ phức tạp, cần sở hữu riêng hoặc có nhiều hành vi theo loại.

Chọn theo **nguyên nhân đã xác nhận**, không chọn cấu trúc phức tạp nhất.

### Bước 5 — Di chuyển caller theo từng phạm vi

Đưa các điểm nhập dữ liệu qua parser; chuyển các phép kiểm tra bất biến chung sang factory hoặc domain policy; thay những nhánh cũ bằng cách sử dụng kết quả đã kiểm tra. Khi vẫn còn bề mặt API cũ, có thể dùng adapter/wrapper tương thích và lộ trình chuyển đổi rõ ràng.

Một wrapper tạm thời giữ rủi ro cho những caller chưa di chuyển, nên cần theo dõi phạm vi còn lại; không tuyên bố đã hoàn tất khi code cũ vẫn là đường đi chính.

### Bước 6 — So sánh trước và sau

Hỏi:

- Khi thêm một mã giao hàng, có nơi nào âm thầm chấp nhận như mã cũ hoặc tính phí mặc định?
- Các luồng tạo đơn có còn tự định nghĩa quy tắc số lượng nguyên dương không?
- Việc thay ngưỡng nghiệp vụ có phải sửa cùng quyết định ở nhiều nơi?
- Tên và ranh giới của parser, policy, value object có đúng trách nhiệm không?
- Test và hợp đồng tích hợp có còn đạt, kể cả tình huống đầu vào lạ?

Nếu chỉ giảm số chuỗi nhưng thêm nhiều lớp chuyển tiếp, tăng phụ thuộc hoặc làm khó triển khai, cần cân nhắc lại.

## 12. Những cách refactor sai dễ gặp

### 12.1. Thay magic string bằng hằng số nhưng vẫn rải cùng chính sách

~~~typescript
const SHIPPING_STANDARD = "ST";
const SHIPPING_EXPRESS = "EX";
~~~

Hằng số giúp tránh lỗi chính tả, nhưng nếu năm nơi vẫn tự xác định **mức phí** và mỗi nơi có bảng giá riêng, vấn đề nhân bản chính sách còn nguyên. **Giảm literal lặp** không đồng nghĩa **gom quyền quyết định**.

### 12.2. Enum có đủ mã nhưng vẫn nhận dữ liệu chưa kiểm chứng

Ép kiểu payload vào enum/union mà không parse có thể đưa mã lạ vào domain. Cần kiểm tra runtime ở ranh giới đáng tin cậy và không che dữ liệu xấu bằng nhánh **default** có kết quả hợp lệ.

### 12.3. Một lớp tiện ích khổng lồ cho mọi quy tắc

**CommonValidator** có thể gom kiểm tra email, số tiền, mã kho và phí giao hàng chỉ vì tất cả đều “validate”. Khi yêu cầu thay đổi, lớp này thành một Large Class nhiều lý do thay đổi. Nhóm theo **khái niệm và quyền sở hữu**, không chỉ theo động từ kỹ thuật.

### 12.4. Gộp các điều kiện tình cờ giống nhau

Đơn bán yêu cầu quantity dương; điều chỉnh tồn kho có thể nhận quantity âm. Chia sẻ một **validateQuantity** rồi ép cả hai theo cùng quy tắc sẽ làm sai nghiệp vụ. Chỉ gom những **bất biến thật sự giống nhau**.

### 12.5. Dùng class/value object cho mọi primitive

Một string thông báo không có bất biến riêng không cần một lớp **MessageValue** nếu lớp đó không giúp người dùng hoặc người bảo trì. Trừu tượng hóa quá mức khiến việc truy vết dữ liệu khó hơn. Ưu tiên tên rõ, API nhỏ và mô hình đúng mức.

### 12.6. Dồn kiểm tra động vào constructor

Tồn kho còn bao nhiêu, khách hàng có hạn mức nào hoặc khuyến mãi có hiệu lực không phụ thuộc **ngữ cảnh và thời điểm**, khó là bất biến vĩnh viễn của một số lượng. Nên đặt ở policy hoặc use case thích hợp; tại thời điểm thực thi cần kiểm tra lại với cơ chế nhất quán.

## 13. Liên hệ với các code smell khác

Primitive Obsession có thể dẫn đến hoặc làm lộ những vấn đề khác, nhưng đừng suy luận máy móc từ tên:

| Code smell | Quan hệ có thể gặp |
| --- | --- |
| **Duplicate Code** | Cùng validation hoặc bảng ánh xạ mã được sao chép ở nhiều nơi. |
| **Shotgun Surgery** | Thêm một mã loại mới buộc sửa nhiều bản sao của cùng quyết định. |
| **Long Method** | Phương thức chứa nhiều nhánh kiểm tra chuỗi và số trước khi làm việc chính. |
| **Large Class** | Một lớp tiện ích gom mọi mã, bộ validate và logic quy tắc không liên quan. |
| **Feature Envy** | Logic xác thực bất biến của khái niệm miền nằm trong adapter hoặc lớp khác. |

Có trường hợp một số switch là hợp lý vì chúng thuộc các trách nhiệm độc lập. Cũng có trường hợp một factory chung là đủ, chưa cần domain service hay kiến trúc phức tạp. Cần kiểm chứng **lý do thay đổi**, **hướng phụ thuộc** và **rủi ro bảo trì thực tế**.

## 14. Bài tập tự đánh giá

### Bài A — Nhận diện mã kiểu không được kiểm soát

~~~typescript
function calculateHandlingFee(kind: string): number {
  if (kind === "NORMAL") return 10_000;
  if (kind === "FRAGILE") return 25_000;
  return 0;
}
~~~

**Câu hỏi:** Điểm đáng nghi nằm ở đâu? Có đủ cơ sở tạo class phân cấp không?

**Hướng phân tích:** **kind** là mã loại biểu diễn bằng string, không được xác thực rõ; mã lạ nhận phí 0. Trước hết cần xác minh tập mã và chính sách phí, phân biệt lỗi của default với quy tắc miễn phí thực sự. Có thể bắt đầu bằng union type, parser và switch exhaustive; chưa đủ bằng chứng để bắt buộc tạo phân cấp class.

### Bài B — Validation khác nhau một chi tiết

API chấp nhận số lượng **1.5** vì chỉ kiểm tra lớn hơn 0, trong khi job yêu cầu số nguyên dương và domain quy định số nguyên an toàn dương.

**Hướng phân tích:** Nếu các luồng cùng tạo OrderLineQuantity, đây là sai lệch rõ. Viết test ở đường API và job, đưa bất biến vào factory chung; mỗi adapter vẫn kiểm tra định dạng đầu vào theo hợp đồng riêng.

### Bài C — Hai quy tắc trông giống nhau

Trường **stockAdjustment** có thể nhận số âm; trường **orderQuantity** phải dương. Nhóm muốn dùng cùng **PositiveQuantity** cho cả hai để tránh lặp.

**Hướng phân tích:** Không hợp lý nếu số âm là nghiệp vụ hợp lệ của điều chỉnh tồn. Hai khái niệm cần ràng buộc khác nhau. Tên chung hoặc phép kiểm tra giống nhau chưa đủ để gộp.

### Bài D — Union type có chặn dữ liệu JSON sai?

Một developer nhận **{ "method": "XP" }** từ HTTP rồi viết ép kiểu **as ShippingMethodCode**.

**Hướng phân tích:** Không. Ép kiểu chỉ thay niềm tin của compiler, không xác thực runtime. Cần parser tại điểm nhận dữ liệu, trả lỗi phù hợp cho mã không được hỗ trợ.

### Bài E — Thêm một mã loại mới

Hệ thống thêm mã giao hàng **SD**. Tập mã đã cập nhật nhưng bộ tính phí, bộ lập kế hoạch và UI còn chỗ chưa xử lý.

**Hướng phân tích:** Dùng kiểm tra tính đầy đủ để tìm những quyết định chưa xử lý, test hợp đồng cho mã mới, rồi phân biệt quyết định thật sự khác nhau (phí, thời gian, hiển thị) với quy tắc bị lặp. Không cần dồn mọi hành vi vào một class chỉ vì cùng switch theo mã.

## 15. Checklist chẩn đoán trong code review

Trước khi đề xuất refactoring Primitive Obsession, kiểm tra các câu hỏi:

- **Mã kiểu:** các mã có tên và nghĩa nghiệp vụ được xác nhận không?
- **Đầu vào:** dữ liệu từ HTTP, CSV, database và message có được xác thực ở ranh giới không?
- **Giá trị lạ:** gặp mã chưa biết hoặc số sai định dạng, hệ thống từ chối hay âm thầm dùng default nguy hiểm?
- **Bất biến:** điều kiện nào thuộc về khái niệm miền, điều kiện nào chỉ thuộc adapter hoặc ca sử dụng?
- **Trùng lặp:** các đoạn mã thực sự triển khai cùng một quy tắc, hay chỉ tình cờ giống biểu thức?
- **Thay đổi:** lần sửa quy tắc hoặc thêm mã trước đó có gây cập nhật thiếu và lỗi hồi quy không?
- **Giải pháp:** union, parser, value object, policy hay polymorphism mang lại lợi ích cụ thể gì?
- **Kiểm thử:** có test biên, mã lạ, dữ liệu không hợp lệ và đường đi qua những caller chính không?
- **Tương thích:** refactor có giữ hợp đồng của dữ liệu lưu trữ, API hoặc message bên ngoài không?

Một mô tả PR có thể viết: “Chuẩn hóa mã phương thức giao hàng tại điểm nhận dữ liệu, thay các kiểm tra danh mục rải rác bằng parser có tập mã rõ ràng; bổ sung test ST/EX/PU và mã không hỗ trợ; giữ riêng các quyết định phí và thời gian giao theo đúng trách nhiệm.” Với việc **thay đổi hành vi** từ mặc định 0 sang từ chối mã lạ, cần ghi rõ đó là sửa bug/chính sách được chấp nhận, cùng ảnh hưởng tới dữ liệu cũ và caller.

## Kết luận

Primitive Obsession đáng chú ý khi **mã loại** hoặc **bất biến nghiệp vụ** bị biểu diễn bằng những giá trị thô, khiến các luồng tự suy luận và kiểm tra theo những cách khác nhau. Dấu hiệu cụ thể gồm magic string, magic number, boolean flags, các nhánh theo mã lặp lại và validation rải rác. Để cải thiện, trước hết hãy xác minh quy tắc và người sở hữu bằng ngữ cảnh, test, chỉ số và lịch sử thay đổi; sau đó chọn mô hình vừa đủ như **literal union**, **parser**, **value object**, **discriminated union** hoặc **policy**. Kết quả mong muốn là dữ liệu hợp lệ được bảo đảm rõ ràng, những quyết định thật sự chung được thống nhất, và mỗi thành phần chỉ gánh trách nhiệm của mình.
