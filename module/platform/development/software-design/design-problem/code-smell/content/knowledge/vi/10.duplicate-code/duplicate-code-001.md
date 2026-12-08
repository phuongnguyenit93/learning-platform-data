# Nhận diện mã trùng lặp (Duplicated Code) theo cú pháp và ý nghĩa

Hai đoạn mã nhìn gần như giống hệt nhau có thể phục vụ **hai quy tắc nghiệp vụ độc lập**. Ngược lại, hai đoạn trông rất khác nhau có thể đang cùng triển khai **một quy tắc**, khiến mỗi lần sửa dễ bỏ sót một nơi. Vì vậy, nhận diện **Duplicated Code** không chỉ là tìm những dòng giống nhau; còn phải hỏi *chúng có cùng ý nghĩa và cùng lý do thay đổi không?*

Bài học thuộc chương **Mã trùng lặp** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module giúp nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery; kết hợp ngữ cảnh, test và chỉ số để tìm rủi ro bảo trì, rồi chọn refactoring phù hợp. Riêng bài này tập trung vào hai góc nhìn bổ sung nhau:

1. **Trùng lặp theo cú pháp (syntactic duplication):** các đoạn mã giống nhau ở ký tự, token hoặc cấu trúc, dù có thể khác tên biến và vài câu lệnh.
2. **Trùng lặp theo ý nghĩa (semantic duplication):** các đoạn thực hiện cùng một hành vi/quy tắc trong phạm vi được xác định, dù cách viết có thể khác nhau.

Một bước chẩn đoán quan trọng nữa là xác định **ý nghĩa nghiệp vụ và lý do thay đổi**. Hai hàm cho ra cùng một con số hôm nay vẫn có thể là hai chính sách phải tiến hóa độc lập.

## 1. Duplicated Code là gì và vì sao đáng quan tâm?

**Duplicated Code** là dấu hiệu một cấu trúc, thuật toán hoặc tri thức đang được diễn đạt ở nhiều nơi. Trong một số trường hợp, nhân bản làm tăng chi phí:

- **Sửa thiếu bản sao:** khi đổi chính sách, developer sửa một nhánh nhưng quên nhánh khác.
- **Sai lệch âm thầm:** các bản sao ban đầu tương đương rồi dần khác nhau vì mỗi nơi được chỉnh một chút.
- **Tốn công đọc và test:** người sửa phải xác minh nhiều đoạn cùng thực hiện một điều.
- **Dễ hình thành Shotgun Surgery:** một yêu cầu nhỏ phải sửa nhiều file hoặc lớp độc lập.
- **Khó xác định nguồn chân lý:** không rõ nơi nào quyết định quy tắc chuẩn và nơi nào chỉ dùng lại.

Tuy nhiên, **đoạn mã lặp không tự động là lỗi, và xóa lặp không tự động là cải thiện**. Một đoạn mã được generator sinh ra nhiều lần có thể do một template duy nhất sở hữu; hai hàm API tương thích có thể cần tách để bảo vệ hợp đồng phiên bản; hai thuật toán có thể được viết tường minh vì ràng buộc hiệu năng đã đo.

Một cách diễn đạt hữu ích của tinh thần **DRY (Don't Repeat Yourself)** là tránh để **cùng một tri thức cần đồng bộ** bị duy trì ở nhiều nơi. Đừng diễn giải DRY thành "không bao giờ được có hai dòng giống nhau".

## 2. Phát hiện theo cú pháp: từ giống văn bản đến giống cấu trúc

Các công cụ phát hiện **code clone** thường phân biệt những mức tương đồng, thường được mô tả bằng Type 1–4. Đây là cách phân loại tham khảo; thuật toán và tên loại cụ thể có thể khác nhau giữa các công cụ.

| Loại | Đặc điểm nhận diện | Ví dụ | Giới hạn của kết luận |
| --- | --- | --- | --- |
| **Type 1 — bản sao gần như nguyên văn** | Giống code sau khi bỏ khác biệt khoảng trắng, format, comment | Cùng khối tính tổng được dán ở hai file | Chưa biết hai nơi có cùng nghiệp vụ không |
| **Type 2 — thay tên/giá trị có hệ thống** | Cùng mẫu token/cấu trúc, nhưng khác identifier, literal, kiểu dữ liệu | `sumPrice` và `sumCost` cùng vòng lặp với tên khác | Hai literal khác nhau có thể đại diện chính sách cố ý khác |
| **Type 3 — gần giống nhưng đã chỉnh sửa** | Khối gốc có thêm/bớt/sửa một số câu lệnh | Bản sao thứ hai thêm điều kiện `isActive` | Phải kiểm tra khác biệt có thay đổi hợp đồng hay chỉ là biến thể nhỏ |
| **Type 4 — tương đồng về hành vi/ý nghĩa** | Cách viết khác rõ rệt, nhưng thực hiện cùng chức năng trong một miền đầu vào | Một hàm dùng vòng lặp, hàm kia dùng `reduce` để tính cùng tổng | Khó chứng minh tương đương cho mọi trường hợp và tác dụng phụ |

### 2.1. Type 1: bản sao nhìn thấy trực tiếp

~~~ts
function itemCountForCheckout(lines: readonly Line[]): number {
  let count = 0;
  for (const line of lines) {
    count += line.quantity;
  }
  return count;
}

function itemCountForPreview(lines: readonly Line[]): number {
  let count = 0; // Tính số lượng để hiển thị
  for (const line of lines) {
    count += line.quantity;
  }
  return count;
}
~~~

Hai thân hàm chỉ khác comment, nên là ứng viên Type 1. Khi cùng khái niệm "tổng số lượng hàng" và cùng quy tắc, ta có thể cân nhắc đặt phép tính ở một nơi dùng chung. Nhưng nếu "số món được tính tiền" khác "số món được giao" ở những trường hợp đặc biệt, phải giữ ngữ nghĩa từng bên.

### 2.2. Type 2: đổi tên và literal, giữ cùng khuôn

~~~ts
function sumPrice(lines: readonly Line[]): number {
  let result = 0;
  for (const row of lines) {
    result += row.priceCents * row.quantity;
  }
  return result;
}

function sumCost(entries: readonly CostEntry[]): number {
  let total = 0;
  for (const entry of entries) {
    total += entry.costCents * entry.quantity;
  }
  return total;
}
~~~

Hai đoạn cùng một cấu trúc cộng nhân; một phép chuẩn hóa tên biến có thể phát hiện mẫu lặp. Tuy nhiên, **giá bán** và **giá vốn** có thể thuộc hai chính sách khác nhau, khác thời điểm ghi nhận, đơn vị, xử lý giảm giá hoặc làm tròn. Sự giống cấu trúc mới chỉ xác định **ứng viên để điều tra**.

### 2.3. Type 3: sao chép rồi chỉnh sửa một phần

~~~ts
function sumAll(lines: readonly Line[]): number {
  let total = 0;
  for (const line of lines) {
    total += line.priceCents * line.quantity;
  }
  return total;
}

function sumActive(lines: readonly Line[]): number {
  let total = 0;
  for (const line of lines) {
    if (!line.active) continue;
    total += line.priceCents * line.quantity;
  }
  return total;
}
~~~

Hai hàm có chung nhiều câu lệnh, nhưng khác nhau ở điều kiện `active`. Có thể trích xuất phép nhân và cộng; cũng có thể giữ nguyên nếu biến thể điều kiện có ý nghĩa độc lập và abstraction chung khiến người dùng phải truyền các cờ khó hiểu. Nếu muốn dùng chung, một hàm `sumLines(lines, predicate)` là lựa chọn **cần đánh giá chi phí API**, không phải đáp án mặc định.

### 2.4. Type 4: khác cách viết, có thể cùng hành vi

Giả sử mọi `quantity` đều là số nguyên không âm và tổng nằm trong miền số nguyên an toàn:

~~~ts
function countWithLoop(lines: readonly Line[]): number {
  let result = 0;
  for (const line of lines) {
    result += line.quantity;
  }
  return result;
}

function countWithReduce(lines: readonly Line[]): number {
  return lines.reduce((sum, line) => sum + line.quantity, 0);
}
~~~

Một công cụ chỉ so sánh văn bản có thể bỏ sót, nhưng hai hàm có cùng kết quả cho tập đầu vào được nêu và không có tác dụng phụ trong thân hàm. Đây là ứng viên **trùng lặp ngữ nghĩa** dù cú pháp khác nhau.

**Ranh giới của khẳng định:** tương đương ngữ nghĩa cần xét miền đầu vào, đầu ra, ngoại lệ, thứ tự xử lý, trạng thái và tác dụng phụ. Test một vài ví dụ chỉ tăng độ tin cậy, không chứng minh hai chương trình tùy ý tương đương trên mọi đầu vào. Với mã phức tạp, chứng minh tương đương tổng quát có thể không khả thi bằng công cụ phân tích tự động.

> Các kiểu `Line` và `CostEntry` trong những ví dụ ngắn ở trên là hình dạng dữ liệu minh họa; có thể hiểu `Line` gồm `priceCents`, `quantity`, `active` và `CostEntry` gồm `costCents`, `quantity`. Chúng không thay thế việc định nghĩa và validate mô hình dữ liệu trong hệ thống thật.

## 3. Hai trục đánh giá độc lập: hình thức và trách nhiệm

Không nên đánh đồng ba mệnh đề:

1. **Trông giống nhau:** các token hoặc cấu trúc tương đồng.
2. **Cho kết quả giống nhau:** các đoạn có hành vi tương đương trên miền đầu vào được xác nhận.
3. **Nên dùng chung một nguồn chân lý:** các đoạn đại diện cho **cùng quy tắc**, cùng chủ sở hữu và nên đổi cùng nhau khi yêu cầu đổi.

Mệnh đề 1 không kéo theo mệnh đề 2. Mệnh đề 2 cũng **không tự động** kéo theo mệnh đề 3.

| | **Cùng một quy tắc/lý do thay đổi** | **Khác quy tắc/lý do thay đổi** |
| --- | --- | --- |
| **Cú pháp giống nhau** | Ứng viên mạnh để gom logic, sau khi kiểm chứng hợp đồng | Có thể là trùng lặp tình cờ; giữ các chính sách riêng hoặc chỉ chia sẻ phép toán thật sự bất biến |
| **Cú pháp khác nhau** | Dễ bị bỏ sót: tìm hai cách diễn đạt cùng hành vi, cân nhắc một nguồn chân lý | Không có cơ sở gom chỉ vì cùng trả về kiểu dữ liệu hoặc cùng dùng vòng lặp |

### 3.1. Giống cú pháp nhưng **khác ý nghĩa**

~~~ts
// Chính sách A: phí xử lý giao dịch, do đội thanh toán quản lý.
function processingFeeCents(subtotalCents: number): number {
  return Math.round(subtotalCents * 0.05);
}

// Chính sách B: điểm thưởng quy đổi, do đội loyalty quản lý.
function rewardCreditCents(subtotalCents: number): number {
  return Math.round(subtotalCents * 0.05);
}
~~~

Hai thân hàm gần như giống hệt và cùng cho kết quả trong tình huống hiện tại. Nhưng phí xử lý có thể tăng thành 6% trong khi ưu đãi loyalty giữ 5%. Nếu tạo một hằng số `SHARED_RATE = 0.05` chỉ vì loại bỏ duplication, nhóm đã **liên kết hai chính sách độc lập**. Đổi một chính sách sẽ âm thầm đổi chính sách kia.

Phương án hợp lý hơn có thể là hai hằng số tên riêng `PROCESSING_FEE_RATE` và `LOYALTY_CREDIT_RATE`, cho dù cùng giá trị, hoặc giữ hai hàm. Nếu có một phép toán chung `calculateRoundedPercentage(amount, rate)` được xác nhận ổn định và đáng dùng, có thể chia sẻ **phép toán**, nhưng không chia sẻ **quyết định chọn tỷ lệ**.

### 3.2. Khác cú pháp nhưng **cùng ý nghĩa**

~~~ts
type Basket = Readonly<{
  tier: "standard" | "vip";
  lines: readonly Readonly<{
    unitPriceCents: number;
    quantity: number;
  }>[];
}>;

function checkoutPayableCents(basket: Basket): number {
  let subtotal = 0;
  for (const line of basket.lines) {
    subtotal += line.unitPriceCents * line.quantity;
  }
  const discountBps = basket.tier === "vip" ? 1_000 : 0;
  return Math.round(subtotal * (10_000 - discountBps) / 10_000);
}

function previewPayableCents(basket: Basket): number {
  const total = basket.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity, 0
  );
  return basket.tier === "vip"
    ? Math.round(total * 9_000 / 10_000)
    : Math.round(total);
}
~~~

Giả định **cùng chính sách giá hiện hành**, đầu vào gồm đơn giá và số lượng là số nguyên không âm, tổng không vượt miền số nguyên an toàn, và cả hai luồng phải dùng cùng quy tắc làm tròn trên tổng, hai hàm này thực hiện cùng phép tính:

- `standard`: trả tổng tiền ban đầu.
- `vip`: trả 90% tổng tiền rồi làm tròn tới cent gần nhất.
- Không sửa dữ liệu đầu vào và không thực hiện I/O.

Một hàm dùng vòng lặp với basis points, hàm kia dùng `reduce` và hằng `9000`. Nếu nhóm chỉ tìm chuỗi giống nhau, nguy cơ **trùng tri thức về chính sách VIP** có thể bị bỏ sót. Khi chính sách VIP đổi, người sửa phải tìm cả hai cách biểu diễn.

Nhưng trước khi gộp vẫn phải hỏi: preview có phải hiển thị **báo giá hiện hành** giống checkout không, hay được phép dùng snapshot chính sách tại thời điểm khác? Nếu hai luồng có hợp đồng khác nhau, cần thiết kế rõ khác biệt đó.

## 4. Phân biệt trùng lặp cú pháp, trùng lặp hành vi và trùng lặp tri thức

Một kỹ thuật thực hành là lập **phiếu so sánh hai đoạn mã**:

| Câu hỏi | Thông tin cần ghi |
| --- | --- |
| Đầu vào | Cùng kiểu và cùng ý nghĩa? Có đơn vị, mặc định, `null` hoặc chính sách phiên bản khác nhau? |
| Đầu ra | Cùng kết quả và định dạng? Có khác độ chính xác hoặc thứ tự kết quả không? |
| Tác dụng phụ | Có ghi DB, phát sự kiện, log, cập nhật cache hoặc gọi mạng không? |
| Điều kiện biên | Có khác ở giỏ rỗng, tiền âm, ngưỡng giảm giá, lỗi, timeout, dữ liệu lịch sử không? |
| Chủ sở hữu | Một nhóm/quy tắc nghiệp vụ hay hai chính sách độc lập? |
| Lý do thay đổi | Khi yêu cầu X đổi, có cần sửa cả hai nơi không? |
| Người dùng và hợp đồng | Có API cũ, giao thức cũ hoặc consumer chưa nâng cấp cần giữ riêng không? |
| Nguồn chân lý | Cả hai bản sao được sửa thủ công hay đều sinh ra từ một schema/template? |

### 4.1. Giống đầu ra chưa chắc giống hành vi

Hai đoạn đều trả `true` cho một trường hợp nhưng khác về:

- **Ngoại lệ:** một bên throw khi dữ liệu không hợp lệ, bên kia trả `false`.
- **Thứ tự đánh giá:** phép gọi trong điều kiện có tác dụng phụ nên đổi thứ tự có thể đổi hành vi.
- **Làm tròn:** tính từng dòng rồi cộng có thể khác cộng trước rồi làm tròn.
- **Thời điểm:** một bên dùng tỷ lệ hiện hành, bên kia dùng tỷ lệ đã chốt khi phát hành hóa đơn.
- **Tính nhất quán:** một bên đọc snapshot dữ liệu, bên kia đọc trạng thái đang thay đổi.
- **Hiệu năng có ràng buộc:** một bên phải không cấp phát trong hot path, bên kia không có yêu cầu này.

Ví dụ làm tròn:

~~~ts
function roundEachThenSum(values: readonly number[]): number {
  return values.reduce((sum, value) => sum + Math.round(value), 0);
}

function sumThenRound(values: readonly number[]): number {
  return Math.round(
    values.reduce((sum, value) => sum + value, 0)
  );
}

// [0.5, 0.5] -> 2 theo roundEachThenSum,
// nhưng 1 theo sumThenRound.
~~~

Hai hàm cùng "tính tổng sau làm tròn", nhưng **không tương đương**. Không thể gộp chỉ vì tên hoặc cấu trúc gần nhau. Trong nghiệp vụ tiền tệ, quy tắc làm tròn là một phần quan trọng của hợp đồng.

### 4.2. Trùng lặp tri thức mới là rủi ro bảo trì đáng chú ý

Giả sử chính sách "khách VIP được giảm 10% trên tổng giỏ hiện hành" được viết bằng:

~~~ts
const payableA = Math.round(subtotal * 0.9);
const payableB = subtotal - Math.round(subtotal * 0.1);
~~~

Hai công thức trông như thể cùng thể hiện giảm giá 10%, nhưng **có thể khác 1 cent ở một số trường hợp biên** do vị trí làm tròn. Muốn đưa về một nguồn chân lý, trước hết phải xác định quy tắc chuẩn: **làm tròn số tiền phải trả** hay **làm tròn số tiền được giảm**? Việc chọn lại quy tắc có thể là **thay đổi hành vi**, cần test và xác nhận nghiệp vụ riêng.

Người phát triển không nên kết luận "hai biểu thức tương đương vì đại số giống nhau" khi dữ liệu có `number`, số thực, phép làm tròn, overflow hoặc bất biến đặc biệt.

## 5. Quy trình nhận diện Duplicated Code có kiểm chứng

~~~mermaid
flowchart TD
    A["Phát hiện ứng viên trùng lặp"] --> B["So sánh text, token, cấu trúc và luồng xử lý"]
    B --> C["Xác định đầu vào, đầu ra, tác dụng phụ, trường hợp biên"]
    C --> D{"Hành vi thực sự tương đương trong miền đã xác nhận?"}
    D -- "Chưa rõ/Không" --> E["Viết test và phân tích khác biệt; không vội gộp"]
    D -- "Có" --> F["Xem chủ sở hữu, chính sách và lý do thay đổi"]
    F --> G{"Cùng tri thức cần được đồng bộ?"}
    G -- "Không" --> H["Giữ tách biệt; có thể chia sẻ toán tử thuần ổn định"]
    G -- "Có" --> I["Kiểm tra churn, lỗi hồi quy, consumer và phạm vi ảnh hưởng"]
    I --> J["Chọn ranh giới dùng chung nhỏ nhất có ý nghĩa"]
    J --> K["Refactor từng bước, chạy test chức năng/contract"]
    K --> L["Quan sát chi phí thay đổi và rủi ro mới"]
~~~

### Bước 1 — Tìm ứng viên, chưa vội sửa

Nguồn phát hiện có thể là:

- Review thủ công, đọc hai luồng nghiệp vụ tương tự.
- Kết quả công cụ phân tích clone theo văn bản, token hoặc AST.
- Cảnh báo block trùng của static analyzer.
- Lịch sử commit cho thấy cùng một quy tắc phải sửa nhiều nơi.
- Bug do một luồng được cập nhật nhưng luồng khác bị bỏ quên.

Đừng dùng một ngưỡng phần trăm giống nhau để thay thế kiểm tra ngữ nghĩa. Công cụ có thể phát hiện nhiều boilerplate ít rủi ro trong khi bỏ sót hai công thức khác cú pháp nhưng cùng chính sách.

### Bước 2 — So sánh **khác biệt** chứ không chỉ phần giống

Đặt hai khối cạnh nhau rồi ghi rõ:

1. Biến, literal, tên trường hoặc hằng nào khác?
2. Có thêm/bớt câu lệnh, điều kiện lọc, lời gọi I/O không?
3. Hai bên có cùng cách xử lý `null`, lỗi, làm tròn, thời gian và đồng thời không?
4. Dữ liệu đầu vào có cùng ý nghĩa và đơn vị không?
5. Các khác biệt có thể là biến thể hợp lệ của một khái niệm chung, hay phản ánh hai hợp đồng độc lập?

Nếu chỉ đổi tên biến, có thể là Type 2. Nếu khác một nhánh, có thể là Type 3. Nhưng phân loại clone **không quyết định** kỹ thuật refactoring.

### Bước 3 — Xác định **cùng lý do thay đổi** hay không

Hỏi người sở hữu nghiệp vụ, đọc mô tả yêu cầu và các PR liên quan. Cần một câu cụ thể như:

> "Màn hình báo giá và checkout đều dùng chính sách giảm giá hiện hành, nên khi chính sách VIP đổi, hai nơi phải cho cùng kết quả."

Nếu không thể phát biểu vì sao hai nơi **phải thay đổi cùng nhau**, đừng tạo abstraction chung chỉ vì chúng đang giống nhau.

### Bước 4 — Dùng test làm bằng chứng

Test trước khi gộp cần bao phủ:

- Các đầu vào bình thường và trường hợp rỗng.
- Điều kiện sát ngưỡng, dữ liệu sai, giá trị biên.
- Quy tắc làm tròn, đơn vị, chính sách theo phiên bản hoặc thời điểm.
- Ngoại lệ và tác dụng phụ có thể quan sát.
- Phần tích hợp thật nếu có tương tác database, file, network hoặc serializer.

**Characterization tests** giúp ghi nhận hành vi đang có của code cũ. Test kỳ vọng từ tài liệu nghiệp vụ giúp xác định **hành vi đúng**. Nếu hai bên đang cho kết quả khác nhau, phải điều tra xem đó là bug cần sửa hay khác biệt hợp đồng cố ý trước khi chuẩn hóa.

### Bước 5 — Chọn refactoring đúng phạm vi

Trước tiên ưu tiên **điểm sở hữu quy tắc**. Với một phép tính thuần đang lặp trong cùng tính năng, `Extract Function` thường đủ. Với trách nhiệm thuộc đối tượng khác, cân nhắc `Move Method`. Với phần biến thể có hợp đồng ổn định, có thể dùng một policy/strategy rõ nghĩa. Chỉ mở rộng thành thư viện dùng chung khi có nhiều consumer thực sự chia sẻ quy tắc.

### Bước 6 — Đánh giá kết quả bằng chi phí thay đổi

Sau khi gộp, một yêu cầu có sửa ít nơi hơn không? Test có bảo vệ được mọi consumer không? Có xuất hiện nhiều `if (mode === ...)`, cờ boolean hoặc phụ thuộc mới khiến hai miền bị ràng buộc không? **Giảm số dòng lặp không đủ để kết luận thành công.**

## 6. Ví dụ refactoring: hai luồng thực sự chia sẻ cùng chính sách

Quay lại hai hàm tính checkout và preview ở mục 3. Giả định nhóm đã xác nhận **cùng chính sách giá hiện hành**, cùng đơn vị cent, cùng miền đầu vào và cùng quy tắc làm tròn. Khi đó có thể chuyển công thức về một nguồn chân lý.

### 6.1. Sau khi tách: một phép tính có tên nghiệp vụ

~~~ts
// pricing.ts
export type Basket = Readonly<{
  tier: "standard" | "vip";
  lines: readonly Readonly<{
    unitPriceCents: number;
    quantity: number;
  }>[];
}>;

function subtotalCents(basket: Basket): number {
  return basket.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity, 0
  );
}

function calculateCurrentPayableCents(basket: Basket): number {
  const subtotal = subtotalCents(basket);
  const discountBps = basket.tier === "vip" ? 1_000 : 0;
  return Math.round(subtotal * (10_000 - discountBps) / 10_000);
}

export function checkoutPayableCents(basket: Basket): number {
  return calculateCurrentPayableCents(basket);
}

export function previewPayableCents(basket: Basket): number {
  return calculateCurrentPayableCents(basket);
}
~~~

Hai hàm công khai vẫn có tên tương ứng với hai luồng, nhưng **quyết định mức giảm và nơi làm tròn** được quản lý tại một vị trí. Chưa cần tạo class trừu tượng, generic rule engine hoặc interface chỉ để thực hiện một phép tính có mục đích rõ.

Nếu hai API công khai từng được sử dụng bởi consumer khác, có thể giữ chúng làm **facade** như trên. Nếu chữ ký phải thay đổi, cần kiểm tra tương thích và kế hoạch di chuyển consumer.

### 6.2. Test kiểm chứng cùng hợp đồng

Ví dụ Vitest cho phiên bản `pricing.ts`:

~~~ts
import { describe, expect, it } from "vitest";
import {
  checkoutPayableCents,
  previewPayableCents,
  type Basket,
} from "./pricing";

describe("hai luồng cùng chính sách giảm giá hiện hành", () => {
  const cases: Array<{
    name: string;
    basket: Basket;
    payableCents: number;
  }> = [
    {
      name: "giỏ rỗng",
      basket: { tier: "standard", lines: [] },
      payableCents: 0,
    },
    {
      name: "khách standard",
      basket: {
        tier: "standard",
        lines: [{ unitPriceCents: 10_000, quantity: 1 }],
      },
      payableCents: 10_000,
    },
    {
      name: "VIP giảm 10%",
      basket: {
        tier: "vip",
        lines: [{ unitPriceCents: 5_000, quantity: 2 }],
      },
      payableCents: 9_000,
    },
    {
      name: "VIP với số lẻ cần làm tròn",
      basket: {
        tier: "vip",
        lines: [{ unitPriceCents: 105, quantity: 1 }],
      },
      payableCents: 95,
    },
    {
      name: "nhiều dòng hàng",
      basket: {
        tier: "vip",
        lines: [
          { unitPriceCents: 250, quantity: 2 },
          { unitPriceCents: 500, quantity: 1 },
        ],
      },
      payableCents: 900,
    },
  ];

  for (const { name, basket, payableCents } of cases) {
    it(name, () => {
      expect(checkoutPayableCents(basket)).toBe(payableCents);
      expect(previewPayableCents(basket)).toBe(payableCents);
    });
  }
});
~~~

Các test trên bảo vệ **kỳ vọng nghiệp vụ và hai đường gọi**. Chúng không chứng minh mọi dữ liệu đều đúng; ở hệ thống thật, cần test dữ liệu không hợp lệ ở ranh giới, số lớn, các loại tiền, thứ tự chiết khấu/thuế và tích hợp checkout nếu có.

Để tránh bỏ sót khác biệt tiềm ẩn, nhóm có thể chạy phiên bản trước và sau trên **cùng bộ dữ liệu được chọn từ hành vi thực**, bao gồm test sinh dữ liệu trong miền hợp lệ. Nếu khác biệt xuất hiện, xác nhận đặc tả trước khi thay đổi hành vi. Test dựa trên **nguồn kỳ vọng độc lập** quan trọng hơn test chỉ so sánh hai hàm mới cùng gọi một implementation: nếu hàm chung tính sai, cả hai vẫn có thể sai giống nhau.

### 6.3. Khi nào gộp không phải lựa chọn đúng?

Nếu checkout dùng tỷ lệ hiện hành, còn preview cần hiển thị **giá đã chốt trong một phiên dùng thử** hoặc tỷ lệ theo từng thời điểm, hai luồng không còn cùng hợp đồng. Khi đó có thể thiết kế `PricePolicySnapshot` hoặc một tham số policy rõ ràng, thay vì giấu sự khác nhau sau một hàm duy nhất đọc biến toàn cục.

Không nên tự thay yêu cầu phiên bản hoặc quy tắc làm tròn trong một commit mang tên "xóa Duplicate Code". **Refactoring** nhằm giữ hành vi quan sát được; việc điều chỉnh hành vi phải được xác nhận và kiểm thử riêng.

## 7. Các trường hợp trùng lặp cần xem xét thận trọng

### 7.1. Mã được sinh tự động

Một client OpenAPI hoặc Protobuf có thể chứa hàng trăm khối gần giống nhau. Nếu các file này được sinh từ **một schema/template** thì nguồn tri thức đã có một nơi sở hữu, dù đầu ra lặp lại. Sửa thủ công có nguy cơ bị ghi đè lần sinh sau.

**Cách đánh giá:** xác định input và generator; nếu duplication thật sự gây chi phí, xem liệu config/template/extension point có thể cải thiện không. Có thể giảm nhiễu lint cho output sinh, nhưng vẫn phải kiểm tra lỗi chức năng, bảo mật và tương thích giao thức.

### 7.2. Mã giữ tương thích phiên bản

API v1 và v2 có thể cùng tính một công thức, nhưng v1 phải giữ tên trường, cách làm tròn hoặc lỗi trả về khác. Không nên gộp cả hai chỉ vì hôm nay cho kết quả giống nhau trên vài test.

**Cách đánh giá:** phân biệt core nghiệp vụ dùng chung với adapter phiên bản; viết contract tests cho v1/v2. Chỉ loại bỏ một API khi có quyết định vòng đời phiên bản, không coi đó là một refactoring thuần túy.

### 7.3. Mã tối ưu hiệu năng

Hai vòng lặp xử lý dữ liệu có thể giống nhau, nhưng một biến thể tránh cấp phát trên hot path, trong khi biến thể còn lại ưu tiên dễ đọc. Gộp bằng các callback/generic abstraction có thể đổi đặc tính runtime.

**Cách đánh giá:** xác định SLO và điểm nóng bằng profiler; benchmark trên tải đại diện; kiểm tra CPU, bộ nhớ, độ trễ đuôi, và hành vi trước/sau. Không mặc định "nhiều code hơn là nhanh" hoặc "dùng chung code luôn chậm".

### 7.4. Giống cú pháp nhưng chính sách độc lập

Phí giao hàng và phí xử lý trả hàng có thể tình cờ cùng mức 20.000 đồng. Nếu một chính sách thay đổi mà chính sách kia không đổi, chia sẻ cùng hằng số `DEFAULT_FEE` là một **trừu tượng sai**.

**Cách đánh giá:** giữ hai hằng số hoặc policy có tên nghiệp vụ rõ. Chỉ trích phép toán thực sự chung, nếu có lợi ích.

### 7.5. Bản sao chỉ chứa boilerplate

Các test có cùng phần dựng fixture, nhiều endpoint cùng log request, hoặc các lớp có constructor đơn giản có thể giống về cú pháp nhưng không tạo chi phí thay đổi đáng kể. Trích xuất setup chung đôi khi làm test khó đọc và tạo phụ thuộc giữa những test đang độc lập.

**Cách đánh giá:** xem bộ setup có cùng quy tắc và thường đổi cùng nhau không. Nếu không, một ít lặp ở test có thể giúp từng test tự giải thích rõ hơn.

## 8. Chọn kỹ thuật refactoring theo loại lặp và lý do thay đổi

| Vấn đề đã xác nhận | Kỹ thuật có thể phù hợp | Cẩn trọng |
| --- | --- | --- |
| Cùng một phép tính thuần trong một tính năng | **Extract Function/Method** | Hợp đồng phải giống nhau: đơn vị, làm tròn, lỗi và các trường hợp biên |
| Nhiều đoạn tính toán cùng khái niệm cần giữ bất biến | **Value Object** hoặc module nghiệp vụ | Không tạo lớp chỉ để thay tên primitive |
| Các lớp con thực sự có hành vi chung ổn định | **Pull Up Method** hoặc composition | Kế thừa sai có thể buộc các biến thể độc lập dính nhau |
| Nhiều bước giống nhau nhưng có biến thể nghiệp vụ rõ | **Strategy/Policy** hoặc hàm nhận hành vi được đặt tên | Tránh một hàm với nhiều boolean và chuỗi chế độ |
| Cùng thuật toán nhưng dữ liệu thuộc một chủ sở hữu khác | **Move Method** hoặc adapter phù hợp | Kiểm tra chiều phụ thuộc và bất biến dữ liệu |
| Nhiều luồng làm một việc nhưng phải giữ giao thức cũ | Core chung + **versioned adapter/facade** | Contract test cho từng phiên bản; không làm hỏng consumer cũ |
| Code generator phát ra các khối lặp | Chỉnh nguồn sinh, template/config hoặc giữ nguyên có chủ đích | Tránh sửa output trực tiếp nếu sẽ bị ghi đè |
| Các chính sách chỉ tình cờ giống nhau | **Giữ riêng**; có thể chia sẻ primitive operation nhỏ | Không chia sẻ hằng số chính sách hoặc abstraction quá tổng quát |

**Một cơ chế dùng chung làm tăng coupling.** Tính đúng đắn của abstraction phụ thuộc vào việc các consumer có thật sự cùng ý nghĩa và cùng lý do thay đổi. Nếu phải thêm liên tiếp `if (source === "checkout")`, `if (version === 1)` hay `specialCase`, hãy xem ranh giới chung có đang quá rộng không.

## 9. Dùng chỉ số và lịch sử thay đổi để ưu tiên

| Bằng chứng/chỉ số | Giá trị trong chẩn đoán | Giới hạn |
| --- | --- | --- |
| **Số khối lặp và độ dài khối lặp** | Gợi ý nơi cần kiểm tra, đặc biệt với logic dài | Khối giống nhau có thể là boilerplate hoặc mã sinh |
| **Tỷ lệ token/AST tương tự** | Giúp phát hiện clone Type 1–3 bị đổi tên, thêm câu lệnh | Không tự hiểu chính sách, ngoại lệ và tác dụng phụ |
| **Code churn / tần suất thay đổi** | Khối lặp được sửa thường xuyên có nguy cơ đồng bộ cao hơn | Ít sửa không có nghĩa không quan trọng hoặc không nguy hiểm |
| **Co-change / file thường sửa cùng** | Một quy tắc có thể bị phân tán trong nhiều file | Nhiều file sinh từ một schema hoặc đổi giao thức đồng bộ là hợp lệ |
| **Bug do sửa lệch** | Bằng chứng trực tiếp về chi phí duy trì bản sao | Cần phân biệt bug với khác biệt nghiệp vụ có chủ ý |
| **Số consumer và hợp đồng** | Ước tính phạm vi ảnh hưởng khi tạo hàm dùng chung | Nhiều consumer không phải lý do duy nhất để chia sẻ |
| **Test hành vi, contract và hiệu năng** | Giúp đánh giá thay đổi có an toàn và đạt mục tiêu không | Coverage cao không bảo đảm các assertion phản ánh hợp đồng đúng |

Thay vì hỏi "module nào có nhiều dòng lặp nhất?", hãy hỏi:

> "Quy tắc nào đang phải sửa nhiều nơi, đã từng lệch nhau, và có thể đưa về một điểm sở hữu rõ ràng mà không làm hỏng hợp đồng hay tăng coupling không?"

Một khối 12 dòng lặp lại trong luồng thanh toán có thể đáng ưu tiên hơn 300 dòng boilerplate do generator sinh. Mức ưu tiên phụ thuộc **tần suất thay đổi, hậu quả khi lệch, test sẵn có và chi phí refactor**.

## 10. Bài tập nhận diện theo cú pháp và ý nghĩa

### Tình huống A — Tên khác, thuật toán giống

Hai hàm duyệt danh sách dòng hàng và cộng `priceCents * quantity`. Một hàm gọi `sumSales`, hàm kia gọi `sumReturns`. Báo cáo clone đánh dấu Type 2.

**Câu hỏi:** có nên lập tức Extract Function?

**Gợi ý:** chưa. Hãy hỏi doanh thu bán và số tiền hoàn có cùng quy tắc (đơn vị tiền, giá áp dụng, phí, thuế, trạng thái lịch sử, làm tròn) hay không. Nếu cùng phép cộng thuần, có thể chia sẻ thao tác toán học nhỏ, nhưng chính sách bán và hoàn tiền có thể phải giữ riêng.

### Tình huống B — Giống hành vi, khác cú pháp

Checkout dùng vòng lặp và basis points, preview dùng `reduce` và hệ số `0.9` để áp dụng giảm giá VIP. Hai màn hình dùng cùng chính sách hiện hành.

**Câu hỏi:** đây là dạng duplication nào và cần bằng chứng gì?

**Gợi ý:** là ứng viên **Type 4 / trùng lặp ngữ nghĩa**; có cùng tri thức chính sách VIP nhưng khác cách biểu diễn. Kiểm tra miền đầu vào, làm tròn, tác dụng phụ, phiên bản chính sách; viết test hành vi cho cả hai luồng, rồi cân nhắc một nguồn chân lý ở tầng tính giá.

### Tình huống C — Hai tỷ lệ bằng nhau

Chính sách phí nền tảng và chính sách thưởng khách hàng đều là 5%, mỗi chính sách do một nhóm khác nhau quản lý. Developer đề nghị tạo `COMMON_PERCENTAGE = 0.05`.

**Câu hỏi:** số giống nhau có đủ lý do tạo hằng số chung?

**Gợi ý:** không. Hai chính sách có cùng giá trị hiện tại nhưng có lý do thay đổi độc lập. Hằng số chung tạo coupling sai. Giữ hai tên tương ứng hoặc chỉ chia sẻ phép tính phần trăm không phụ thuộc chính sách.

### Tình huống D — Clone sinh từ schema

Một SDK được sinh tự động chứa nhiều hàm serialize gần như giống nhau. Công cụ phát hiện hơn 100 clone.

**Câu hỏi:** nên sửa nơi nào?

**Gợi ý:** tìm schema, template và phiên bản generator; xác định chi phí thật. Nếu cần cải thiện, sửa nguồn sinh hoặc cấu hình và kiểm tra khả năng tái sinh, protocol. Không vá thủ công từng file output rồi bị ghi đè.

### Tình huống E — Gộp xong nhưng phải thêm cờ

Sau khi trích chung `calculateFee(mode, isLegacy, isReturn, customerType)`, mỗi lần đổi chính sách của một luồng lại thêm một cờ và nhiều điều kiện. Các unit test phải biết tất cả tổ hợp cờ.

**Câu hỏi:** dấu hiệu nào cho thấy abstraction đã sai?

**Gợi ý:** các consumer không thực sự chia sẻ một trách nhiệm ổn định; việc gộp đã chuyển duplication thành **conditional complexity** và coupling. Cần phân lại chính sách độc lập, chỉ giữ phần thuật toán chung nếu có, rồi kiểm chứng từng hợp đồng.

## 11. Checklist khi review Duplicated Code

- [ ] Đã phân biệt clone **giống văn bản/token/cấu trúc** với clone **giống hành vi**.
- [ ] Đã kiểm tra **miền đầu vào, đầu ra, tác dụng phụ, ngoại lệ và các ca biên** của từng đoạn.
- [ ] Đã hỏi liệu hai đoạn có **cùng chính sách, cùng chủ sở hữu và cùng lý do thay đổi**.
- [ ] Đã phân biệt code gốc với **mã sinh, mã phiên bản và mã tối ưu hiệu năng**.
- [ ] Đã xem lịch sử PR/bug để tìm **chi phí đồng bộ và sửa thiếu bản sao**.
- [ ] Đã có test đặc tả hành vi hiện tại và test kỳ vọng nghiệp vụ độc lập.
- [ ] Đã xác định **nguồn chân lý** phù hợp cho quy tắc cần chia sẻ.
- [ ] Đã chọn kỹ thuật nhỏ nhất giải quyết nguyên nhân, không chỉ xóa các dòng giống nhau.
- [ ] Đã kiểm tra abstraction mới có tạo cờ chế độ, phụ thuộc vòng hoặc thay đổi dây chuyền không.
- [ ] Đã xem sau refactor hành vi và hợp đồng có giữ nguyên, chi phí thay đổi có giảm không.

### Ghi nhớ

**Trùng lặp theo cú pháp giúp tìm ứng viên; trùng lặp theo ý nghĩa giúp kiểm tra hành vi; cùng tri thức và cùng lý do thay đổi mới là cơ sở mạnh để quyết định chia sẻ.** Không phải mọi đoạn giống nhau đều cần gộp, và không phải mọi quy tắc lặp đều được viết giống nhau. Hãy dùng ngữ cảnh, test, lịch sử sửa đổi và chỉ số để nhận diện rủi ro thực, rồi chọn refactoring bảo vệ đúng trách nhiệm và hợp đồng nghiệp vụ.
