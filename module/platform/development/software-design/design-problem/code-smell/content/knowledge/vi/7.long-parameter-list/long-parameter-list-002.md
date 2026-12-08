# Phát hiện tham số cùng loại dễ bị truyền nhầm vị trí

Một lời gọi hàm có thể **biên dịch thành công** nhưng vẫn sai nghiệp vụ vì hai đối số cùng kiểu được truyền ngược vị trí. Ví dụ, hai mã tài khoản đều là chuỗi; hai số tiền đều là số; hai mốc thời gian đều biểu diễn bằng mili giây. Trình biên dịch thường không biết tham số nào là **nguồn**, tham số nào là **đích**, hoặc số nào là **số tiền gốc**, số nào là **phí dịch vụ**.

Đây là một nguy cơ thường gặp khi chẩn đoán **Long Parameter List (danh sách tham số dài)**. Danh sách dài khiến người đọc khó nhớ thứ tự, nhưng vấn đề nghiêm trọng hơn có thể xuất hiện ngay cả với **hai tham số cùng kiểu**. Cốt lõi là **mức độ phân biệt ý nghĩa** của các tham số tại lời gọi, chứ không chỉ là số lượng.

Trong chương **Danh sách tham số dài**, bài này tập trung vào việc phát hiện các cặp hoặc nhóm tham số dễ bị hoán đổi, kiểm chứng tác hại bằng ngữ cảnh, test và lịch sử thay đổi, rồi cân nhắc **Introduce Parameter Object**, tên tham số rõ nghĩa hoặc kiểu dữ liệu chuyên biệt khi phù hợp. Tư duy này cũng giúp nhận diện trách nhiệm và rủi ro bảo trì ở các code smell khác mà không refactor máy móc.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận ra tham số có **cùng kiểu kỹ thuật** nhưng **khác vai trò nghiệp vụ**.
2. Giải thích vì sao hệ thống kiểu có thể không phát hiện việc truyền nhầm vị trí.
3. Xem chữ ký hàm và các vị trí gọi để đánh giá rủi ro, kể cả khi chỉ có hai tham số.
4. Phân biệt lựa chọn **đặt tên rõ**, **parameter object**, **value object** và **kiểu định danh chuyên biệt**.
5. Thiết kế kiểm thử bảo vệ ý nghĩa từng tham số và di chuyển API một cách an toàn.

## 1. Lời gọi hợp lệ về kiểu chưa chắc hợp lệ về ý nghĩa

Xét một chức năng tạo **bản nháp yêu cầu chuyển khoản**. Trong bài, hàm chỉ tạo dữ liệu; nó **không chuyển tiền thật**.

~~~typescript
type TransferDraft = {
  sourceAccountId: string;
  destinationAccountId: string;
  amountVnd: number;
  serviceFeeVnd: number;
  note: string;
};

function createTransferDraft(
  sourceAccountId: string,
  destinationAccountId: string,
  amountVnd: number,
  serviceFeeVnd: number,
  note: string
): TransferDraft {
  return {
    sourceAccountId,
    destinationAccountId,
    amountVnd,
    serviceFeeVnd,
    note
  };
}
~~~

Một lời gọi đúng:

~~~typescript
const payerAccountId = "account-payer";
const payeeAccountId = "account-payee";

const draft = createTransferDraft(
  payerAccountId,
  payeeAccountId,
  200_000,
  2_000,
  "Thanh toán đơn hàng"
);
~~~

Nếu lập trình viên vô tình đổi hai đối số đầu, TypeScript vẫn chấp nhận:

~~~typescript
const wrongDraft = createTransferDraft(
  payeeAccountId,   // Sai: đây là tài khoản nhận.
  payerAccountId,   // Sai: đây là tài khoản gửi.
  200_000,
  2_000,
  "Thanh toán đơn hàng"
);
~~~

**Vì sao không có lỗi kiểu?** Hai tham số đầu đều là **string**, hai tham số tiếp theo đều là **number**. TypeScript kiểm tra sự phù hợp của kiểu, không tự suy ra **vai trò nguồn/đích** hay **tiền gốc/phí** từ tên biến. Đổi **amountVnd** và **serviceFeeVnd** cũng được kiểm tra kiểu chấp nhận, dù có thể gây hậu quả nghiệp vụ.

Hàm minh họa này không có validation. Ngay cả khi thêm kiểm tra số tiền dương và hai tài khoản khác nhau, việc hoán đổi hai mã tài khoản vẫn có thể vượt qua: cả hai mã đều hợp lệ và khác nhau. **Kiểm tra tính hợp lệ của từng giá trị không đồng nghĩa kiểm tra đúng vai trò của giá trị trong lời gọi.**

### 1.1. Cần phân biệt ba khái niệm

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Kiểu kỹ thuật** | Giá trị là string, number, Date, UUID, object nào? | Hai mã tài khoản cùng là string. |
| **Vai trò nghiệp vụ** | Giá trị đại diện điều gì trong thao tác này? | Tài khoản nguồn và tài khoản đích. |
| **Hợp đồng tham số** | Hàm mong giá trị ở vị trí nào, có đơn vị và ràng buộc gì? | Tham số thứ nhất là nguồn; thứ hai là đích. |

Cùng kiểu không nhất thiết cùng vai trò. Ngược lại, cùng vai trò nhưng khác cách biểu diễn (chẳng hạn thời điểm dạng Date và số mili giây) vẫn có thể sinh lỗi khi chuyển đổi. Bài này tập trung vào nhóm đầu tiên: **giá trị cùng loại bị truyền sai vị trí**.

## 2. Vì sao Long Parameter List làm rủi ro tăng?

Khi gọi một hàm có nhiều đối số theo vị trí, người đọc thường phải nhìn ngược về chữ ký để hiểu từng giá trị. Nếu những đối số liền kề còn cùng kiểu, việc kiểm tra bằng mắt trở nên khó hơn.

~~~typescript
function planDelivery(
  pickupPostalCode: string,
  dropoffPostalCode: string,
  windowStartMs: number,
  windowEndMs: number,
  baseFeeVnd: number,
  insuranceFeeVnd: number,
  customerNote: string
): void {
  // Ví dụ chữ ký; phần thân không thuộc phạm vi bài này.
}
~~~

Một lời gọi có nhiều giá trị "trông giống nhau":

~~~typescript
planDelivery(
  "700000",
  "100000",
  1_800_000_000_000,
  1_800_003_600_000,
  35_000,
  5_000,
  "Giao tại quầy lễ tân"
);
~~~

Khi review, chỉ từ các literal rất khó phân biệt **điểm lấy/điểm giao**, **bắt đầu/kết thúc cửa sổ giao**, **phí cơ bản/phí bảo hiểm**. Việc hoán đổi cặp đầu, cặp thời gian hoặc cặp phí đều không nhất thiết tạo lỗi kiểu.

Vấn đề trở nên đáng chú ý hơn khi chữ ký được gọi ở nhiều nơi, tham số mới thường xuyên được thêm vào, hoặc sai vai trò gây hậu quả lớn như giao nhầm địa điểm hay tính phí sai.

Tuy vậy, **không có ngưỡng số tham số phổ quát** để kết luận thiết kế sai. Một hàm với hai tham số string là nguồn và đích có thể nguy hiểm hơn một hàm với năm tham số có kiểu khác nhau, tên rõ và chỉ được dùng trong một phạm vi nhỏ.

### 2.1. Những dạng nhóm tham số dễ nhầm

| Nhóm | Ví dụ | Nguy cơ |
| --- | --- | --- |
| **Cùng kiểu chuỗi** | sourceAccountId và destinationAccountId | Đảo chiều nghiệp vụ mà kiểu vẫn hợp lệ. |
| **Cùng kiểu số, cùng đơn vị** | amountVnd và serviceFeeVnd | Đổi số tiền gốc thành phí hoặc ngược lại. |
| **Cùng kiểu số, khác đơn vị** | timeoutMs và timeoutSeconds | Sai lệch lớn vì số có vẻ hợp lệ ở cả hai vị trí. |
| **Cùng kiểu thời điểm** | windowStartAt và windowEndAt | Khoảng thời gian bị đảo, có thể bị chặn muộn hoặc xử lý sai. |
| **Cùng kiểu định danh** | customerId và orderId khi đều là string | Truy vấn/sửa nhầm thực thể nếu hệ thống không phân biệt ID. |
| **Nhiều cờ boolean** | notify, dryRun, includeArchived | Một cặp true/false khó thể hiện ý nghĩa tại lời gọi. |
| **Tham số tùy chọn cùng kiểu** | region?, locale?, channel? | Dễ nhầm vị trí khi bỏ trống một giá trị hoặc thêm đối số mới. |

**Tham số cùng loại** ở đây là những tham số người gọi có thể thay chỗ mà không bị rào cản kiểm tra kiểu hoặc cú pháp chặn lại. Điều này bao gồm cùng kiểu nguyên thủy, các alias có cùng biểu diễn và đôi khi cả các kiểu object tương thích theo hệ thống kiểu cấu trúc.

## 3. Quy trình phát hiện trong mã hiện có

### Bước 1 — Đọc chữ ký hàm theo từng vị trí

Đừng chỉ đếm đối số. Hãy ghi ra mỗi tham số có **tên, kiểu, đơn vị, vai trò** và **điều kiện hợp lệ**. Với ví dụ tạo bản nháp:

| Vị trí | Tên | Kiểu | Vai trò |
| --- | --- | --- | --- |
| 1 | sourceAccountId | string | Tài khoản bị ghi nợ nếu chuyển khoản được thực thi. |
| 2 | destinationAccountId | string | Tài khoản thụ hưởng. |
| 3 | amountVnd | number | Số tiền chuyển, đơn vị VND. |
| 4 | serviceFeeVnd | number | Phí dịch vụ, đơn vị VND. |
| 5 | note | string | Nội dung chuyển khoản. |

Cặp 1–2 cùng kiểu nhưng **khác vai trò và có tính thứ tự**. Cặp 3–4 cùng kiểu và đơn vị nhưng **khác ý nghĩa**. Đây là hai vị trí đáng khảo sát.

### Bước 2 — Đọc các vị trí gọi, nhất là nơi dùng literal

~~~typescript
createTransferDraft("A", "B", 200_000, 2_000, "Đơn 123");
~~~

Đoạn trên khó kiểm tra bằng mắt hơn lời gọi dùng biến có tên rõ. Ngay cả khi biến được đặt tên tốt, vẫn phải xem liệu chữ ký có dễ bị hiểu sai khi API mở rộng hay không.

Hãy kiểm tra caller trong các luồng khác nhau, nơi có giá trị rỗng hoặc mặc định, các lệnh gọi xuyên tầng, mã được sinh và những lời gọi vừa thay đổi. Một phương thức có nhiều caller quan trọng thường cần ưu tiên xem xét hơn một helper ngắn, riêng tư và ổn định.

### Bước 3 — Thử đảo một cặp giá trị về mặt lập luận

Đặt câu hỏi: **Nếu đổi thứ tự hai đối số, mã có biên dịch không? Có test nào phát hiện không? Sai lệch có thể xảy ra ở dữ liệu hoặc hành vi nào?**

Đây là **phép thử tư duy** hoặc bài kiểm thử trên mã cô lập. Không đổi giá trị thật ở luồng sản xuất để thử. Một cặp tham số được xem là đáng nghi khi hoán đổi được hệ thống kiểu chấp nhận và hợp đồng nghiệp vụ có thể thay đổi đáng kể.

### Bước 4 — Đối chiếu lịch sử và yêu cầu

Xem các thay đổi có mục đích liên quan, lỗi từng xuất hiện, phản hồi code review, test và đặc tả. Nếu nhiều lần thay chữ ký khiến caller truyền nhầm, đó là bằng chứng tác hại. Nếu API ổn định, có tài liệu và caller ít thay đổi, rủi ro có thể thấp hơn.

Một số hành vi là **đối xứng**: trong phép cộng hai số, đổi vị trí thường không đổi kết quả. Nhưng không được suy rộng từ tính đối xứng của một biểu thức sang toàn bộ nghiệp vụ. **Khoảng cách từ A đến B** có thể bằng khoảng cách từ B đến A trong mô hình đơn giản, còn **chuyển tiền từ A sang B** chắc chắn khác chuyển từ B sang A.

### Bước 5 — Xác nhận mức độ và chọn cách giảm rủi ro

Đặt ưu tiên theo **khả năng hoán đổi**, **mức tác động khi sai**, **tần suất thay đổi**, **số caller**, và **lưới an toàn hiện có**. Dùng số cặp cùng kiểu hoặc số đối số như công cụ khoanh vùng, không biến chúng thành quy tắc tự động phải refactor.

## 4. Rủi ro có thể không nằm ở độ dài của danh sách

Xét hai chữ ký:

~~~typescript
function subtract(a: number, b: number): number {
  return a - b;
}

function renderReport(
  report: Report,
  formatter: Formatter,
  timezone: Timezone,
  locale: Locale,
  permission: PermissionPolicy
): RenderedReport {
  // Tên các kiểu chỉ mang tính minh họa.
  throw new Error("Not implemented in this example");
}
~~~

Hàm **subtract** chỉ có hai tham số cùng kiểu nhưng **không giao hoán**: subtract(10, 3) khác subtract(3, 10). Nếu giá trị là các đại lượng nghiệp vụ như doanh thu và chi phí, việc đảo vị trí có thể đáng kể.

Hàm **renderReport** có năm tham số nhưng mỗi tham số là một khái niệm chuyên biệt. Nó vẫn có thể có Long Parameter List hoặc phụ thuộc quá nhiều thành phần; tuy nhiên, riêng nguy cơ **hoán đổi các giá trị cùng kiểu** chưa thể kết luận chỉ bằng số lượng tham số.

Như vậy, cần phân biệt:

- **Dấu hiệu về số lượng:** nhiều tham số làm chữ ký và lời gọi khó theo dõi.
- **Dấu hiệu về tương thích kiểu:** một số tham số dễ thay chỗ mà hệ thống kiểu không phản đối.
- **Dấu hiệu về trách nhiệm:** hàm có đang nhận quá nhiều thông tin vì thực thi nhiều nhiệm vụ độc lập không?

Ba dấu hiệu có thể liên quan nhưng cần **bằng chứng khác nhau** trước khi chọn kỹ thuật refactoring.

## 5. Giải pháp đầu tiên: đặt tên và làm rõ ở call site

Đôi khi chữ ký chưa cần thay đổi. Cải thiện tên biến và cách gọi đã giúp người đọc nhận diện vai trò.

~~~typescript
const debitAccountId = "account-payer";
const creditAccountId = "account-payee";
const transferAmountVnd = 200_000;
const transferServiceFeeVnd = 2_000;

createTransferDraft(
  debitAccountId,
  creditAccountId,
  transferAmountVnd,
  transferServiceFeeVnd,
  "Thanh toán đơn hàng"
);
~~~

Điều này hữu ích ở caller, nhưng **không thay đổi hệ thống kiểu**: vẫn có thể vô tình đặt creditAccountId vào vị trí debitAccountId. Việc đổi tên không giải quyết tận gốc nếu API có nhiều caller và thứ tự thường bị nhầm.

Cần bảo đảm thuật ngữ trong tên thực sự nhất quán. **Source/destination**, **debit/credit** và **sender/recipient** có thể diễn tả các góc nhìn khác nhau; không nên chọn một cặp từ chỉ vì nghe quen. Với nghiệp vụ phức tạp, hãy xác nhận định nghĩa và góc nhìn với tài liệu sản phẩm.

## 6. Dùng parameter object để gắn giá trị với tên vai trò

Trong TypeScript/JavaScript, có thể truyền **một object có thuộc tính được đặt tên rõ** thay vì nhiều đối số theo vị trí:

~~~typescript
type CreateTransferDraftArgs = Readonly<{
  sourceAccountId: string;
  destinationAccountId: string;
  amountVnd: number;
  serviceFeeVnd: number;
  note: string;
}>;

function createTransferDraftNamed(
  args: CreateTransferDraftArgs
): TransferDraft {
  return {
    sourceAccountId: args.sourceAccountId,
    destinationAccountId: args.destinationAccountId,
    amountVnd: args.amountVnd,
    serviceFeeVnd: args.serviceFeeVnd,
    note: args.note
  };
}

const namedDraft = createTransferDraftNamed({
  sourceAccountId: payerAccountId,
  destinationAccountId: payeeAccountId,
  amountVnd: 200_000,
  serviceFeeVnd: 2_000,
  note: "Thanh toán đơn hàng"
});
~~~

Ở call site, người review nhìn thấy **tên thuộc tính đứng cạnh giá trị**, không cần nhớ đối số thứ mấy là nguồn hay đích. Với một object literal mới tạo, TypeScript thường phát hiện thiếu thuộc tính bắt buộc hoặc gõ sai tên thuộc tính, miễn là kiểm tra kiểu được bật và không bị bỏ qua bằng kiểu như **any**.

### 6.1. Parameter object giúp gì, và không giúp gì?

| Vấn đề | Parameter object giúp gì? | Giới hạn |
| --- | --- | --- |
| Nhớ thứ tự nhiều đối số | Thuộc tính có tên, thứ tự khai báo ở caller không quyết định ý nghĩa. | Người viết vẫn có thể gán **sai giá trị** cho thuộc tính đúng tên. |
| Thêm một tham số mới | Dễ nhận diện nghĩa của thuộc tính mới, ít phụ thuộc thứ tự cũ. | Thêm thuộc tính bắt buộc vẫn đòi cập nhật caller; không tự bảo đảm tương thích. |
| Hai tham số cùng kiểu | Tránh lỗi truyền sai **vị trí** trong lời gọi theo vị trí. | Không tự phân biệt hai string nếu người viết gán lộn dữ liệu. |
| Nhiều nơi truyền cùng nhóm dữ liệu | Có thể dùng chung một cấu trúc có ý nghĩa nghiệp vụ. | Không nên tạo túi tham số khổng lồ chứa thông tin không liên quan. |

Một đối tượng tham số chỉ thật sự hữu ích khi các trường cùng phục vụ một **thao tác hoặc khái niệm nhất quán**. Nếu gộp vô tội vạ thành **CommonOptions** hàng chục trường không liên quan, ta chỉ chuyển Long Parameter List thành một object khó hiểu.

### 6.2. Parameter object khác value object

**Parameter object** chủ yếu cải thiện giao diện gọi và gom dữ liệu thường đi cùng nhau. **Value object** còn thể hiện một khái niệm nghiệp vụ với **bất biến** và có thể cung cấp hành vi phù hợp.

Ví dụ, thời gian giao hàng có bắt đầu và kết thúc:

~~~typescript
type DeliveryWindow = Readonly<{
  startsAtMs: number;
  endsAtMs: number;
}>;

function createDeliveryWindow(
  startsAtMs: number,
  endsAtMs: number
): DeliveryWindow {
  if (
    !Number.isSafeInteger(startsAtMs) ||
    !Number.isSafeInteger(endsAtMs) ||
    endsAtMs <= startsAtMs
  ) {
    throw new Error("Khoảng thời gian giao hàng không hợp lệ");
  }

  return { startsAtMs, endsAtMs };
}
~~~

Đối tượng có tên giúp ngăn đảo vị trí khi **sử dụng** cửa sổ giao hàng, còn hàm tạo giúp kiểm tra bất biến **kết thúc phải sau bắt đầu**. Lưu ý hai số ở chính hàm tạo vẫn có thể được truyền ngược; kiểm tra bất biến sẽ bắt nhiều trường hợp đảo mốc nhưng không biến hai number thành hai kiểu khác nhau. Có thể dùng object có tên ngay ở hàm tạo nếu caller thường xuyên nhầm.

## 7. Dùng kiểu dữ liệu chuyên biệt để phân biệt các giá trị khác ý nghĩa

Khi **customerId** và **orderId** đều là string, việc đặt alias kiểu đơn thuần trong TypeScript **không tạo ra rào cản giữa hai ID**:

~~~typescript
type CustomerId = string;
type OrderId = string;

function findOrderForCustomer(
  orderId: OrderId,
  customerId: CustomerId
): void {
  // ...
}

const customerId: CustomerId = "customer-1";
const orderId: OrderId = "order-1";

// Hai alias đều tương thích với string, nên không chặn lỗi hoán đổi:
findOrderForCustomer(customerId, orderId);
~~~

Một lựa chọn là **branded type** để tăng khác biệt ở thời điểm kiểm tra kiểu:

~~~typescript
declare const customerIdBrand: unique symbol;
declare const orderIdBrand: unique symbol;

type BrandedCustomerId = string & {
  readonly [customerIdBrand]: true;
};

type BrandedOrderId = string & {
  readonly [orderIdBrand]: true;
};

function linkOrderToCustomer(
  orderId: BrandedOrderId,
  customerId: BrandedCustomerId
): void {
  // ...
}

declare const validCustomerId: BrandedCustomerId;
declare const validOrderId: BrandedOrderId;

linkOrderToCustomer(validOrderId, validCustomerId); // Hợp lệ về kiểu.
// linkOrderToCustomer(validCustomerId, validOrderId); // Lỗi TypeScript.
~~~

**Giới hạn quan trọng:** branded type trong TypeScript chủ yếu bảo vệ **lúc biên dịch**. Việc dùng ép kiểu không an toàn có thể bỏ qua rào cản; dữ liệu nhận từ HTTP, JSON hoặc database vẫn phải được xác thực và chuyển đổi tại ranh giới. Không được coi việc "đặt brand" là kiểm tra runtime tự động.

Đồng thời, hai tài khoản nguồn và đích vẫn đều là **AccountId**, dù AccountId là branded type. Brand phân biệt **loại thực thể**; nó không mặc nhiên phân biệt **vai trò nguồn/đích của cùng một loại thực thể**. Với hai vai trò này, một object có tên thường là giải pháp rõ ràng hơn; chỉ tạo thêm kiểu vai trò chuyên biệt nếu đó là khái niệm thực sự cần được bảo vệ và không làm tăng độ phức tạp vô ích.

### 7.1. Kiểu số và đơn vị đo

Tham số **amountVnd**, **serviceFeeVnd**, **durationMs** và **durationSeconds** đều có thể là number nhưng không có cùng ý nghĩa. Tên kèm đơn vị giúp review tốt hơn; một **Money** hoặc **Duration** value object có thể tăng an toàn khi quy tắc số học phức tạp.

Tuy nhiên, dùng Money cho hai số **gốc** và **phí** vẫn chưa chặn được việc hoán đổi giữa chúng nếu cả hai đều là Money. Kiểu mạnh giải quyết **khác loại** tốt hơn **khác vai trò trong cùng loại**. Chọn ranh giới kiểu và object theo lỗi thực tế cần tránh.

## 8. Khi nào nên giữ tham số theo vị trí?

Không phải hàm nào có nhiều đối số cùng kiểu cũng cần parameter object.

- Hàm **nội bộ, nhỏ, ổn định**, lời gọi nằm ngay cạnh chữ ký và thứ tự dễ hiểu có thể giữ nguyên.
- Toán học hoặc API chuẩn đã có quy ước thứ tự được cộng đồng hiểu rõ có thể ưu tiên giữ hợp đồng để tránh làm người dùng bất ngờ.
- Một hàm trong vòng lặp hiệu năng nhạy cảm có thể cần xem xét chi phí phân bổ và tính tối ưu của trình biên dịch trước khi thay cấu trúc lời gọi; không suy đoán rằng object chắc chắn nhanh hơn hoặc chậm hơn.
- API công khai, giao diện với hệ thống ngoài hoặc mã được sinh tự động có thể khó thay đổi ngay; có thể tạo **lớp bọc có tên** bên trong phạm vi kiểm soát.

Điều quan trọng là **đánh giá khả năng nhầm và hậu quả**, không dùng quy tắc cứng rằng cứ ba hay bốn tham số là phải gom.

### 8.1. Dấu hiệu nên ưu tiên cải thiện

Ngược lại, hãy ưu tiên xử lý khi cùng lúc có những yếu tố như: nhiều tham số liền kề cùng kiểu, thứ tự không tự giải thích, thường xuyên thêm hoặc bỏ tham số, caller dùng literal khó đọc, sai lệch nghiệp vụ khó phát hiện, hoặc có lỗi thực tế do hoán đổi.

Với hệ thống có hậu quả lớn, đôi khi chỉ một cặp **source/destination** là đủ lý do thêm rào cản rõ ràng dù tổng số tham số ít.

## 9. Kiểm thử để phát hiện truyền nhầm vị trí

### 9.1. Test cần xác nhận vai trò, không chỉ sự tồn tại của kết quả

Nếu chỉ kiểm tra hàm trả về object, test không phát hiện việc đảo nguồn và đích. Hãy kiểm tra đúng **giá trị được gán vào từng trường**, với dữ liệu phân biệt rõ hai vai trò.

~~~typescript
it("giữ đúng tài khoản nguồn, tài khoản đích và từng số tiền", () => {
  const draft = createTransferDraft(
    "account-source",
    "account-destination",
    200_000,
    2_000,
    "Thanh toán đơn hàng"
  );

  expect(draft).toEqual({
    sourceAccountId: "account-source",
    destinationAccountId: "account-destination",
    amountVnd: 200_000,
    serviceFeeVnd: 2_000,
    note: "Thanh toán đơn hàng"
  });
});
~~~

Nếu hai fixture đều là cùng một ID, hoặc amount và fee cùng giá trị, test sẽ khó phát hiện hoán đổi. Hãy chọn **giá trị cố ý khác nhau** và diễn đạt tên theo vai trò. Không nên tạo expected result bằng chính hàm hoặc phép ánh xạ đang được kiểm tra vì có thể lặp lại sai lầm.

Test trên **hàm thuần tạo bản nháp** là bước đầu. Nếu hệ thống có luồng chuyển khoản thật, test tích hợp phải đảm bảo đúng người gửi/người nhận, giới hạn tiền, quyền truy cập, xử lý giao dịch và idempotency; bài này không thay thế các biện pháp đó.

### 9.2. Test ở vị trí caller quan trọng hơn một số trường hợp

Nếu lỗi xảy ra do **caller** truyền đối số ngược, test riêng trong hàm nhận có thể vẫn xanh: hàm nhận đã xử lý đúng những gì được truyền. Test ở điểm xây dựng lời gọi hoặc trong use case mới có thể phát hiện **mối liên hệ giữa dữ liệu nguồn và tham số đích**.

Ví dụ:

- Form lấy **tài khoản bị trừ tiền** từ người gửi; test rằng nó được đưa vào **sourceAccountId**.
- Form lấy **tài khoản thụ hưởng** từ người nhận; test rằng nó được đưa vào **destinationAccountId**.
- Phí tính từ bảng phí được đưa vào **serviceFeeVnd**; tổng tiền chuyển được đưa vào **amountVnd**.

Tách ra hai mức kiểm chứng: **hợp đồng của hàm nhận** và **ánh xạ từ ngữ cảnh của caller**.

### 9.3. Dùng phản ví dụ để kiểm tra rào cản

Sau khi chuyển sang parameter object, thử viết một lời gọi có các thuộc tính đảo **vị trí xuất hiện**:

~~~typescript
const stillCorrect = createTransferDraftNamed({
  note: "Thanh toán đơn hàng",
  serviceFeeVnd: 2_000,
  destinationAccountId: payeeAccountId,
  amountVnd: 200_000,
  sourceAccountId: payerAccountId
});
~~~

Thứ tự thuộc tính khác đi nhưng ý nghĩa vẫn giữ nguyên. Đây là lợi ích quan trọng của **đối số theo tên**. Tuy nhiên, lời gọi sau vẫn có thể sai mà compiler không phát hiện:

~~~typescript
const stillWrong = createTransferDraftNamed({
  sourceAccountId: payeeAccountId,        // Gán sai giá trị.
  destinationAccountId: payerAccountId,   // Gán sai giá trị.
  amountVnd: 200_000,
  serviceFeeVnd: 2_000,
  note: "Thanh toán đơn hàng"
});
~~~

Vì vậy, **parameter object giảm rủi ro hoán đổi do vị trí**, đồng thời làm mã dễ review; nó không chứng minh ánh xạ nghiệp vụ từ dữ liệu nguồn là đúng. Vẫn cần test của caller và kiểm tra hợp đồng.

## 10. Lựa chọn kỹ thuật refactoring theo vấn đề thật sự

| Vấn đề được xác nhận | Kỹ thuật phù hợp | Điều cần lưu ý |
| --- | --- | --- |
| Caller dễ quên vai trò vì nhiều tham số cùng kiểu. | **Introduce Parameter Object**, hoặc dùng named arguments nếu ngôn ngữ hỗ trợ. | Thuộc tính có tên không tự chống gán sai dữ liệu. |
| Hai ID thuộc **hai loại thực thể** khác nhau đều là string. | **Replace Primitive with Object**, branded type hoặc kiểu định danh riêng. | Kiểm tra dữ liệu runtime; alias thường chưa đủ để phân biệt. |
| Hai tham số luôn xuất hiện như một khái niệm có bất biến. | **Introduce Parameter Object** rồi phát triển thành value object phù hợp. | Định nghĩa bất biến đúng, ví dụ bắt đầu trước kết thúc. |
| Hàm nhận nhiều thuộc tính sẵn có của **cùng một đối tượng hợp lệ**. | Cân nhắc **Preserve Whole Object** nếu không phá ranh giới phụ thuộc. | Tránh truyền cả entity chỉ để lấy một trường, gây kết dính sai tầng. |
| Tham số là nhiều cờ quyết định các hành vi khác nhau. | Cân nhắc **Remove Flag Argument**, tách API theo ý định hoặc option có tên. | Kiểm chứng các nhánh và tính tương thích. |
| Hàm có quá nhiều tham số vì đang xử lý nhiều nghiệp vụ độc lập. | **Extract Function**, **Extract Class** hoặc điều chỉnh trách nhiệm. | Object tham số không chữa được vấn đề một hàm làm quá nhiều việc. |
| API ngoài không thể thay chữ ký ngay. | Tạo wrapper/adapter có tên, di chuyển caller theo từng bước. | Giữ hợp đồng cũ khi cần và kiểm tra tương thích. |

Không nên chuyển mọi hàm thành nhận một **RequestData** khổng lồ. Nếu object chỉ là túi chứa ID, cấu hình, logger, callback, chính sách giá, trạng thái UI và hàng chục thông số không liên quan, Long Parameter List có thể đã bị **che** thay vì được giải quyết.

### 10.1. Liên hệ với những code smell khác

- **Long Method:** nhiều tham số có thể đi kèm nhiều nhánh phải hiểu cùng lúc. Nhưng đổi chữ ký không đủ nếu luồng vẫn khó đọc.
- **Large Class:** một lớp truyền các nhóm tham số qua nhiều phương thức có thể đang sở hữu quá nhiều trách nhiệm; cần xem lý do thay đổi.
- **Duplicate Code:** nếu cùng nhóm tham số được gom và kiểm tra giống nhau ở nhiều nơi, có thể cần một chính sách/kiểu dữ liệu dùng chung, nhưng phải xác minh ý nghĩa nghiệp vụ thực sự chung.
- **Feature Envy:** một hàm nhận hàng loạt thuộc tính của đối tượng khác để áp dụng bất biến của đối tượng ấy có thể đang đặt hành vi sai nơi. Tuy nhiên, bộ định dạng/adapter đọc nhiều trường để hiển thị có thể hoàn toàn hợp lý.
- **Shotgun Surgery:** thêm một tham số vào nhiều chữ ký và caller có thể làm thay đổi lan rộng. Nếu nhiều nơi phải sửa cùng một quy tắc, hãy tìm chủ sở hữu thay vì chỉ gom đối số.

Tên code smell chỉ giúp nêu giả thuyết; quyết định refactoring phải dựa trên **tác động và bằng chứng bảo trì**.

## 11. Di chuyển API sang dạng an toàn mà không làm đổi hành vi

Giả sử createTransferDraft theo vị trí đang có nhiều caller. Một lộ trình thận trọng:

1. **Ghi rõ hợp đồng hiện tại:** vai trò, đơn vị, giá trị mặc định, xử lý lỗi, tính tương thích.
2. **Bổ sung test:** đặc biệt những cặp dễ đảo và dữ liệu đi qua caller quan trọng.
3. **Tạo API mới có tên:** ví dụ createTransferDraftNamed nhận CreateTransferDraftArgs.
4. **Di chuyển caller từng nơi:** biểu diễn từng giá trị bằng thuộc tính đúng tên, kiểm tra ánh xạ nghiệp vụ và test.
5. **Giữ wrapper tương thích khi cần:** API cũ gọi API mới bằng ánh xạ rõ ràng.
6. **Gỡ đường cũ khi đủ điều kiện:** chỉ sau khi không còn caller hoặc hoàn tất lộ trình version/migration, phù hợp quyền sở hữu API.

Ví dụ wrapper chuyển tiếp:

~~~typescript
/** @deprecated Ưu tiên createTransferDraftNamed để rõ vai trò. */
function createTransferDraftLegacy(
  sourceAccountId: string,
  destinationAccountId: string,
  amountVnd: number,
  serviceFeeVnd: number,
  note: string
): TransferDraft {
  return createTransferDraftNamed({
    sourceAccountId,
    destinationAccountId,
    amountVnd,
    serviceFeeVnd,
    note
  });
}
~~~

Wrapper giữ kết quả dữ liệu cũ trong ví dụ, nhưng chữ ký cũ **vẫn có rủi ro hoán đổi** cho caller chưa di chuyển. Đừng tuyên bố đã xóa toàn bộ code smell khi wrapper còn là bề mặt sử dụng chính. Với API công khai, cần xem yêu cầu tương thích và cách thông báo phiên bản mới.

**Giữ trách nhiệm và hành vi:** nếu API cũ có xác thực, chuẩn hóa dữ liệu, ngoại lệ hay side effect, đường chuyển tiếp phải bảo toàn chúng. Chuyển chữ ký là refactoring cấu trúc khi hành vi không đổi; đổi thứ tự nghiệp vụ hoặc ý nghĩa tham số là thay đổi hợp đồng cần xét riêng.

## 12. Chỉ số và tín hiệu thực tế khi chẩn đoán

Một số cách khoanh vùng hữu ích:

| Tín hiệu | Cách dùng | Giới hạn |
| --- | --- | --- |
| **Số lượng tham số** | Tìm chữ ký khó đọc, đặc biệt nơi thường thêm mới. | Không có ngưỡng áp dụng cho mọi API. |
| **Số cặp liền kề cùng kiểu** | Ưu tiên kiểm tra vùng dễ đảo vị trí. | Cặp không liền kề vẫn có thể nhầm; kiểu giống không chắc là vấn đề. |
| **Nhóm ID, number, boolean** | Tìm các nhóm không thể phân biệt rõ bằng hệ thống kiểu. | Một số nhóm có ý nghĩa đối xứng hoặc đã có hợp đồng ổn định. |
| **Số caller và tần suất thay đổi** | Ưu tiên API có phạm vi ảnh hưởng rộng, hay bị chỉnh chữ ký. | Nhiều caller không tự chứng minh lỗi thiết kế. |
| **Lỗi/PR review liên quan tham số** | Bằng chứng trực tiếp cho tác hại. | Không có lỗi được ghi nhận chưa có nghĩa rủi ro bằng không. |
| **Kiểm thử ánh xạ caller** | Xác định test có thực sự phân biệt nguồn/đích, tiền/phí. | Test xanh không bảo vệ điều chưa được kiểm tra. |

Nếu công cụ phân tích tĩnh báo Long Parameter List, hãy đọc chữ ký và caller trước khi quyết định. Một phương thức với tám tham số riêng biệt có thể ít rủi ro hoán đổi hơn một phương thức có ba số đều biểu diễn tiền theo những vai trò khác nhau.

Với những phần hệ thống quan trọng, đánh giá thêm **mức độ tác động khi nhầm**, chứ không chỉ số trường hợp có thể nhầm. Một lỗi chọn sai thứ tự ngày tháng có thể khiến báo cáo sai; một lỗi đảo vai trò nguồn/đích trong lệnh tiền hoặc định tuyến dữ liệu nhạy cảm có thể nghiêm trọng hơn.

## 13. Những phản ví dụ giúp tránh refactoring máy móc

### Phản ví dụ A — Hai number nhưng việc hoán đổi không đổi hành vi

~~~typescript
function sum(a: number, b: number): number {
  return a + b;
}
~~~

Với phép cộng thuần trên những giá trị số phù hợp, hoán đổi a và b về mặt số học không làm thay đổi tổng. Có thể không cần parameter object chỉ vì hai tham số có cùng kiểu. Tuy nhiên, khi dùng số dấu phẩy động trong JavaScript, cần nhớ các trường hợp đặc biệt và khác biệt biểu diễn; đừng lấy ví dụ cộng thuần để chứng minh mọi phép toán trên number đều giao hoán trong mọi hệ quả hệ thống.

### Phản ví dụ B — Hai ID cùng loại nhưng khác vai trò

~~~typescript
function connectAccounts(
  sourceAccountId: string,
  destinationAccountId: string
): void {
  // ...
}
~~~

Hàm chỉ có hai tham số. Nhưng nếu làm sai chiều quan hệ, tác động có thể lớn. Một object với hai thuộc tính có tên hoặc API tách rõ hành động có thể đáng giá hơn lời gọi vị trí. **Độ dài bằng hai không miễn trừ việc chẩn đoán.**

### Phản ví dụ C — Gộp thông số không liên quan vào một object

~~~typescript
type EverythingOptions = {
  customerId: string;
  logger: Logger;
  retryCount: number;
  discountRate: number;
  windowStartMs: number;
  windowEndMs: number;
  uiTheme: string;
};
~~~

Nếu một hàm cần tất cả các trường này vì làm nhiều nghiệp vụ khác nhau, việc thay chữ ký dài bằng EverythingOptions chưa giúp ranh giới trách nhiệm rõ hơn. Hãy tìm lý do các thành phần cần thay đổi; chỉ nhóm dữ liệu **có liên hệ nghiệp vụ thật**.

### Phản ví dụ D — Có kiểu khác nhau nhưng vẫn truyền sai ý nghĩa

Một trường có thể được tính từ giá trị sai trước khi đưa vào hàm. Chẳng hạn, tỷ lệ được tính theo phần trăm nhưng được chuyển thành phân số sai ở caller; kiểu number riêng không tự ngăn hết lỗi. Chẩn đoán danh sách tham số dài là một phần trong kiểm tra hợp đồng; cần xác minh dữ liệu và đơn vị ở ranh giới.

## 14. Bài tập tự đánh giá

### Tình huống 1 — Nhìn lời gọi, đoán lỗi

~~~typescript
function bookRoom(
  checkInMs: number,
  checkOutMs: number,
  nightlyRateVnd: number,
  cleaningFeeVnd: number
): void {
  // ...
}
~~~

Một caller truyền cleaningFeeVnd vào vị trí nightlyRateVnd và ngược lại.

**Câu hỏi:** Tại sao trình biên dịch không phản đối? Biện pháp nào giúp phát hiện?

**Hướng phân tích:** Cả hai là number, đúng kiểu kỹ thuật nhưng khác vai trò. Kiểm thử phải dùng hai số khác nhau và xác nhận từng trường chi phí; object có tên làm rõ lời gọi. Với ngày nhận/trả, cần kiểm tra bất biến thời gian, nhưng không được mặc định nó phát hiện mọi lỗi ánh xạ.

### Tình huống 2 — Type alias đã đủ chưa?

~~~typescript
type StartAtMs = number;
type EndAtMs = number;

function reserveWindow(start: StartAtMs, end: EndAtMs): void {
  // ...
}
~~~

**Câu hỏi:** TypeScript có cấm reserveWindow(endAtMs, startAtMs) không?

**Hướng phân tích:** Không, nếu cả hai alias chỉ là number thông thường. Dùng object có thuộc tính tên rõ, hoặc kiểu/value object thể hiện bất biến khi cần. Alias tên đẹp hỗ trợ người đọc nhưng không tạo rào cản kiểu giữa hai number.

### Tình huống 3 — Parameter object có ngăn mọi hoán đổi?

Lời gọi createTransferDraftNamed truyền sourceAccountId bằng biến payeeAccountId và destinationAccountId bằng payerAccountId.

**Hướng phân tích:** Không. Object giúp tránh phụ thuộc **thứ tự đối số**, nhưng không phát hiện mọi trường hợp gán nhầm dữ liệu cùng kiểu vào thuộc tính có tên. Cần test tại caller và xác minh dữ liệu nguồn–đích.

### Tình huống 4 — Có nên refactor một hàm nội bộ?

Một helper chỉ có ba đối số number, được gọi một lần ngay bên dưới định nghĩa và không thay đổi qua nhiều năm. Các tên biểu diễn rõ ba thành phần của công thức, kết quả có test đầy đủ.

**Hướng phân tích:** Có thể giữ nguyên. Đánh giá tác động thực tế trước khi thêm object/kiểu mới. Chỉ refactor nếu có bằng chứng việc thay nhầm hoặc thêm tham số đang gây khó đọc, khó sửa hay lỗi.

### Tình huống 5 — Thêm tham số gây sửa hàng chục nơi

Một chính sách miễn phí vận chuyển nhận nhiều tham số rời rạc và được gọi từ API, job và màn hình. Mỗi lần thêm ngưỡng mới, nhóm phải đổi mọi chữ ký và đã có bug do một nơi dùng quy tắc cũ.

**Hướng phân tích:** Ngoài nguy cơ truyền nhầm vị trí, có thể tồn tại **Shotgun Surgery** hoặc chính sách phân tán. Cần xác định chủ sở hữu quy tắc, gom dữ liệu có liên hệ, giữ hợp đồng giữa các tầng và viết test cho các đường tích hợp. Chỉ gộp thành object chung mà tiếp tục sao chép quyết định chưa chữa nguyên nhân.

## 15. Checklist khi review chữ ký có nhiều tham số cùng kiểu

Trước khi chấp nhận hoặc refactor chữ ký, hãy tự trả lời:

- **Ý nghĩa:** mỗi tham số đại diện giá trị nào, đơn vị gì, vai trò gì?
- **Khả năng hoán đổi:** hai giá trị có thể đảo vị trí mà kiểu vẫn chấp nhận không?
- **Tác hại:** nếu nhầm, dữ liệu, tiền, quyền hoặc hành vi sẽ sai ra sao?
- **Caller:** lời gọi có thể đọc được mà không phải liên tục đối chiếu chữ ký không?
- **Dữ liệu nhóm:** có nhóm thuộc cùng một khái niệm với bất biến rõ ràng không?
- **Kiểu:** alias có thật sự phân biệt semantic type hay chỉ đổi tên string/number?
- **Kiểm thử:** có ca dùng giá trị khác nhau và xác nhận đúng ánh xạ vai trò không?
- **Tương thích:** nếu đổi API, có caller ngoài phạm vi kiểm soát hoặc hợp đồng công khai cần chuyển tiếp không?
- **Trách nhiệm:** danh sách dài do cách truyền dữ liệu hay do hàm đang gánh nhiều việc độc lập?

Mô tả thay đổi trong pull request nên nêu rõ **rủi ro đã phát hiện và kết quả bảo vệ**. Ví dụ: “Chuyển createTransferDraft sang tham số object có tên để caller không phụ thuộc thứ tự nguồn/đích và tiền/phí; bổ sung test xác nhận ánh xạ từng trường; giữ nguyên dữ liệu trả về và có wrapper chuyển tiếp cho các caller cũ.” Đây là tiêu chí đánh giá cụ thể hơn nhận xét “hàm có quá nhiều tham số”.

## Kết luận

Rủi ro lớn của danh sách tham số dài không chỉ là khó đọc mà còn là **những giá trị cùng kiểu có thể bị hoán đổi mà trình biên dịch vẫn chấp nhận**. Hãy đánh giá tên, kiểu, đơn vị, vai trò, caller và hậu quả khi đảo vị trí; dùng test phân biệt giá trị nguồn–đích hoặc tiền gốc–phí để bảo vệ hành vi. **Introduce Parameter Object** làm rõ tên thuộc tính và giảm phụ thuộc thứ tự; **value object** và **kiểu chuyên biệt** có thể bảo vệ thêm khái niệm và bất biến, nhưng mỗi cách có giới hạn riêng. Không áp dụng ngưỡng số tham số hay refactoring máy móc: quyết định tốt phải dựa vào bằng chứng về lỗi, chi phí bảo trì và ranh giới trách nhiệm thực tế.
