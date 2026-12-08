# Bản đồ các nhóm dấu hiệu và lộ trình học từ nhận diện đến kiểm chứng

> **Chương:** Tổng quan Code Smell  
> **Chuyên đề:** `SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL`

Một phương thức dài, một lớp ôm quá nhiều việc hay vài đoạn mã giống nhau chưa tự động là lỗi. Chúng là **code smell (mùi mã)**: dấu hiệu gợi ý rằng cách tổ chức mã *có thể* gây khó đọc, khó sửa, dễ làm thay đổi lan rộng hoặc tăng chi phí kiểm thử. Nhiệm vụ của người phát triển là biến dấu hiệu thành **giả thuyết có thể kiểm chứng** trước khi quyết định refactoring.

Bài này cung cấp bản đồ các nhóm code smell, tập trung vào **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery**, đồng thời xây dựng lộ trình từ nhận diện, thu thập bằng chứng, bảo vệ hành vi bằng test đến lựa chọn cách tái cấu trúc phù hợp với ngữ cảnh.

Sau bài học, bạn có thể:

- Phân loại những biểu hiện thường gặp theo **độ phức tạp, trách nhiệm, trùng lặp, phụ thuộc và tác động khi thay đổi**.
- Phân biệt **dấu hiệu quan sát được**, **nguyên nhân nghi vấn** và **quyết định thiết kế**.
- Tìm bằng chứng từ luồng nghiệp vụ, lịch sử thay đổi, test, chỉ số và cấu trúc phụ thuộc.
- Đề xuất refactoring nhỏ, có tiêu chí thành công, hoặc giải thích hợp lý vì sao **chưa nên sửa**.

## 1. Từ code smell đến một vấn đề cần giải quyết

Code smell không đồng nghĩa với bug, và refactoring không mặc nhiên làm chương trình chạy nhanh hơn. Một bug là hành vi sai so với yêu cầu; code smell là tín hiệu về thiết kế có thể làm việc thay đổi mã về sau khó khăn hơn. **Refactoring** là thay đổi cấu trúc bên trong trong khi giữ nguyên hành vi quan sát được theo hợp đồng hiện có. Nếu thay đổi quy tắc nghiệp vụ, đó là thay đổi chức năng và cần được kiểm chứng riêng.

Hãy phân biệt ba tầng suy nghĩ:

| Tầng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Quan sát** | Điều gì đang hiện diện trong mã? | `CheckoutService.placeOrder` vừa tính tiền, lưu đơn, vừa gửi thông báo. |
| **Giả thuyết** | Vì sao điều đó có thể gây hại? | Mỗi lần đổi cách tính giảm giá phải sửa và kiểm tra lại cả quy trình đặt hàng. |
| **Kiểm chứng** | Có chứng cứ nào ủng hộ hoặc bác bỏ? | Các commit trước đều sửa chung hàm này; test khó cô lập quy tắc giá; lỗi hồi quy đã từng xuất hiện. |

Một hàm 80 dòng có thể là phép biến đổi dữ liệu tuyến tính, ổn định và dễ đọc. Một hàm 20 dòng vẫn có thể khó bảo trì nếu nó trộn nhiều chính sách nghiệp vụ, truy cập cơ sở dữ liệu và gọi API ngoài. **Số dòng là tín hiệu để xem xét, không phải phán quyết.**

## 2. Bản đồ năm nhóm code smell

Các nhóm dưới đây là cách tổ chức kiến thức để định hướng điều tra; ranh giới không tuyệt đối. Một đoạn mã có thể mang nhiều dấu hiệu cùng lúc.

| Nhóm dấu hiệu | Câu hỏi chẩn đoán | Ví dụ điển hình | Rủi ro cần kiểm chứng |
| --- | --- | --- | --- |
| **Phình to (Bloaters)** | Đơn vị mã có quá nhiều chi tiết hoặc trách nhiệm? | Long Method, Large Class, Long Parameter List, Data Clumps | Khó hiểu, khó tách test, nhiều lý do phải sửa cùng một nơi |
| **Cản trở thay đổi (Change Preventers)** | Một yêu cầu nhỏ làm phải sửa nhiều nơi, hoặc một thành phần đổi vì nhiều lý do không liên quan? | Shotgun Surgery, Divergent Change, Parallel Inheritance Hierarchies | Dễ bỏ sót điểm sửa, tăng số file và bước kiểm thử khi thay đổi |
| **Mã có thể giảm bớt (Dispensables)** | Có logic lặp hay cấu trúc tồn tại mà không mang thêm ý nghĩa? | Duplicate Code, Dead Code, Speculative Generality, Lazy Class | Quy tắc bị sao chép, sửa lệch nhau, tốn công hiểu phần không cần thiết |
| **Gắn kết sai chỗ (Couplers)** | Thành phần có biết quá sâu hoặc phụ thuộc quá nhiều vào thành phần khác? | Feature Envy, Message Chains, Inappropriate Intimacy | Thay đổi dữ liệu bên ngoài kéo theo thay đổi ở mã phụ thuộc |
| **Dấu hiệu lạm dụng mô hình đối tượng (Object-Orientation Abusers)** | Cấu trúc kế thừa, trạng thái hoặc nhánh điều kiện có còn phản ánh đúng miền bài toán? | Refused Bequest, Temporary Field, Switch Statements trong một số ngữ cảnh | Mô hình khó mở rộng, quan hệ kế thừa không hợp lý, trạng thái khó hiểu |

```mermaid
flowchart TD
    A["Quan sát code smell"] --> B["Phình to / trách nhiệm"]
    A --> C["Thay đổi lan tỏa"]
    A --> D["Trùng lặp / phần thừa"]
    A --> E["Phụ thuộc sai chỗ"]
    A --> F["Mô hình đối tượng bất hợp lý"]
    B --> B1["Long Method · Large Class"]
    C --> C1["Shotgun Surgery"]
    D --> D1["Duplicate Code"]
    E --> E1["Feature Envy"]
    F --> F1["Kế thừa / trạng thái / nhánh"]
    B1 --> G["Thu thập bằng chứng và kiểm chứng"]
    C1 --> G
    D1 --> G
    E1 --> G
    F1 --> G
    G --> H["Chọn refactoring hoặc giữ nguyên có lý do"]
```

### Hai trục bổ sung để đọc bản đồ

**Phạm vi biểu hiện:** Long Method thường dễ nhận thấy trong một phương thức; Large Class trong một lớp; Shotgun Surgery phải quan sát *một yêu cầu thay đổi đi qua nhiều thành phần*. Chỉ đọc một file có thể không thấy vấn đề ở cấp module.

**Tính chất bằng chứng:** một số smell xuất hiện trong mã nguồn tĩnh (sao chép thuật toán, truy cập quá sâu vào thuộc tính); một số chỉ rõ ràng khi xem lịch sử sửa đổi, pull request và cách nhóm kiểm thử. Vì thế, công cụ phân tích tĩnh hỗ trợ tìm ứng viên nhưng không đủ để kết luận.

## 3. Năm dấu hiệu trọng tâm: nhận diện và kiểm chứng

| Dấu hiệu | Quan sát ban đầu | Câu hỏi kiểm chứng | Refactoring *có thể* thích hợp |
| --- | --- | --- | --- |
| **Long Method** | Một hàm nhiều bước, nhiều nhánh, trộn tính toán với I/O | Các bước có tên và trách nhiệm riêng không? Nhánh nào thay đổi độc lập? Có test mô tả đầu vào/đầu ra? | Extract Method/Function, Replace Temp with Query khi phù hợp, tách tính toán thuần khỏi tác dụng phụ |
| **Large Class** | Một lớp xử lý nhiều quy tắc, trường dữ liệu và cộng tác viên | Những nhóm phương thức có dùng những tập dữ liệu khác nhau? Có các lý do thay đổi độc lập? | Extract Class, Extract Interface, chuyển trách nhiệm sang thành phần sở hữu đúng |
| **Duplicate Code** | Hai hay nhiều đoạn logic trông giống hoặc cùng thực hiện một quy tắc | Chúng có **cùng ngữ nghĩa** và cùng lý do thay đổi không? Có khác nhau về làm tròn, ngoại lệ, chính sách? | Extract Function, gom quy tắc vào một nơi, Template Method/Strategy khi thật sự cần |
| **Feature Envy** | Phương thức liên tục đọc dữ liệu và gọi phương thức của đối tượng khác | Quy tắc thuộc trách nhiệm của đối tượng nào? Việc di chuyển có làm lộ dữ liệu hoặc tăng phụ thuộc? | Move Method, đưa hành vi gần dữ liệu, hoặc tách một domain service/policy |
| **Shotgun Surgery** | Một thay đổi nhỏ thường buộc sửa nhiều file/lớp | Các điểm sửa có cùng một quy tắc nguồn hay là các trách nhiệm khác nhau? Lịch sử commit có xác nhận? | Gom quy tắc, đóng gói thay đổi, tạo điểm mở rộng/cấu hình chung nếu hợp lý |

### 3.1. Long Method: độ dài chỉ là điểm bắt đầu

Xét một hàm đặt hàng lần lượt kiểm tra tồn kho, áp mã giảm giá, tính thuế, lưu dữ liệu và gửi email. Vấn đề không đơn thuần là tổng số dòng; hàm trộn **quy tắc nghiệp vụ**, **giao dịch dữ liệu** và **tương tác bên ngoài**. Dấu hiệu đáng chú ý là một lần thay đổi thuế có thể ảnh hưởng luồng gửi thông báo dù hai việc không cùng trách nhiệm.

Cách điều tra: đánh dấu từng đoạn theo mục đích, ghi những biến được chia sẻ giữa các đoạn, xác định đầu vào/đầu ra và nơi phát sinh tác dụng phụ. Nếu có các nhóm thao tác có tên rõ ràng và kiểm thử độc lập được, hãy thử Extract Method. Nếu việc tách khiến phải truyền hàng chục tham số hoặc chia rời một thuật toán vốn liền mạch, cần xem lại ranh giới thay vì tách máy móc.

### 3.2. Large Class: một lớp, nhiều lý do thay đổi

Ví dụ `OrderManager` vừa quản lý trạng thái đơn hàng, quy tắc khuyến mãi, mẫu email, xuất báo cáo và kết nối thanh toán. Hãy nhóm các phương thức theo dữ liệu chúng dùng và theo **lý do thay đổi**: điều chỉnh khuyến mãi khác với thay nhà cung cấp email. Nếu các nhóm tách biệt và có các bài test riêng, có cơ sở để tách lớp.

Ngược lại, một lớp nhiều dòng vì chứa bảng ánh xạ ổn định hoặc một mô hình tập trung có tính kết dính cao chưa chắc cần chia nhỏ. Số phương thức, số trường dữ liệu và các chỉ số cohesion chỉ là gợi ý; cần đọc ý nghĩa nghiệp vụ và các điểm gọi thực tế.

### 3.3. Duplicate Code: giống cú pháp chưa chắc giống quy tắc

Hai màn hình có thể cùng tính tổng tiền hàng trước thuế:

```ts
type Line = { unitPriceCents: number; quantity: number };

function receiptSubtotal(lines: Line[]): number {
  return lines.reduce((sum, line) => sum + line.unitPriceCents * line.quantity, 0);
}

function previewSubtotal(lines: Line[]): number {
  return lines.reduce((sum, line) => sum + line.unitPriceCents * line.quantity, 0);
}
```

Nếu cả hai thực sự sử dụng **cùng khái niệm tiền hàng trước thuế**, cùng chính sách cho mọi trường hợp, có thể gom thành `calculateSubtotal(lines)`. Trước khi gom, hãy hỏi: phiếu thu có cần tính hàng hoàn trả khác bản xem trước không? Một bên có bao gồm phí vận chuyển hay các quy tắc làm tròn riêng không? Nếu chính sách khác nhau, ép chung vì vài dòng trùng nhau có thể tạo điều kiện rẽ nhánh phức tạp hơn.

Điều nên gom là **tri thức nghiệp vụ có cùng lý do thay đổi**, không phải mọi đoạn mã có hình dáng giống nhau.

### 3.4. Feature Envy: hành vi đang ở đúng chủ sở hữu chưa?

```ts
function discountFor(customer: Customer, amount: number): number {
  const tier = customer.membership.tier;
  const points = customer.membership.points;
  return tier === "GOLD" && points >= 500 ? amount * 0.05 : 0;
}
```

Hàm liên tục khai thác cấu trúc bên trong `customer.membership`. Nếu mức chiết khấu là hành vi cốt lõi của hội viên, một thiết kế đáng thử là `customer.membership.discountFor(amount)`. Nếu quy tắc phụ thuộc chiến dịch, thị trường và ngày hiệu lực, một `DiscountPolicy` riêng có thể đúng hơn. **Move Method** chỉ có ích khi trách nhiệm được đặt đúng; chuyển mọi quy tắc vào đối tượng dữ liệu có thể tạo **Large Class** mới.

Khi đánh giá, hãy phân biệt mã điều phối vốn phải gọi nhiều dịch vụ với mã liên tục đọc trường nội bộ của một đối tượng để đưa ra quyết định thay nó.

### 3.5. Shotgun Surgery: một yêu cầu, nhiều điểm sửa

Giả sử quy tắc tính phí mới phải sửa đồng thời ở `CheckoutService`, `ReceiptExporter`, `EmailSummary` và một tác vụ đối soát. Nếu các vị trí đang **tự tính cùng một loại phí**, một thay đổi quy tắc có nguy cơ bị áp dụng thiếu hoặc không thống nhất. Kiểm chứng bằng cách theo dõi một yêu cầu thực tế qua lịch sử PR: những file nào thay đổi cùng nhau và vì sao?

Nếu mỗi thành phần làm việc riêng như đổi API, cập nhật giao diện, sửa migration, việc sửa nhiều file có thể là bình thường. Shotgun Surgery đáng xử lý khi **một quyết định nghiệp vụ duy nhất bị phân tán** và các điểm sửa buộc phải đồng bộ.

Phân biệt với **Divergent Change**: Shotgun Surgery là *một lý do thay đổi → nhiều thành phần phải sửa*; Divergent Change là *một thành phần → bị sửa vì nhiều lý do độc lập*.

## 4. Ví dụ xuyên suốt: từ dấu hiệu đến quyết định

Một ứng dụng giả định có vùng `A` và `B`, với tỷ lệ phí **minh họa** lần lượt 10% và 20% (không phải mức thuế/phí pháp lý của quốc gia nào). Hai nơi đều tự tính tổng tiền:

```ts
type Region = "A" | "B";
type Order = { region: Region; lines: Line[] };

function checkoutTotal(order: Order): number {
  const base = order.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity, 0
  );
  const rate = order.region === "A" ? 0.10 : 0.20;
  return Math.round(base * (1 + rate));
}

function receiptTotal(order: Order): number {
  const base = order.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity, 0
  );
  const rate = order.region === "A" ? 0.10 : 0.20;
  return Math.round(base * (1 + rate));
}
```

**Nhận diện:** có Duplicate Code trong phép tính tiền và bảng phí. **Giả thuyết:** khi thay đổi phí vùng `A`, nhóm phải sửa hai chỗ; nếu quên một chỗ, số tiền ở checkout và biên lai khác nhau. **Bằng chứng cần tìm:** hai nơi có thật sự dùng cùng một quy tắc, lịch sử thay phí trước đây có thay cả hai nơi, và test hiện hành có khẳng định tính nhất quán không.

Chỉ sau khi xác nhận cùng quy tắc, ta có thể thử đưa phép tính về một hàm có tên nghiệp vụ:

```ts
const RATE_BY_REGION: Record<Region, number> = { A: 0.10, B: 0.20 };

function calculateOrderTotal(order: Order): number {
  const subtotal = order.lines.reduce(
    (sum, line) => sum + line.unitPriceCents * line.quantity, 0
  );
  return Math.round(subtotal * (1 + RATE_BY_REGION[order.region]));
}

// Các luồng checkout và xuất biên lai cùng gọi calculateOrderTotal(order).
```

Kết quả mong muốn không phải chỉ là ít dòng hơn: **có một nơi sở hữu quy tắc**, có thể kiểm thử riêng và giảm nguy cơ cập nhật lệch. Hàm chung vẫn cần hợp đồng rõ về cách làm tròn, đơn vị tiền (ở đây là đơn vị nhỏ nhất), giá trị âm, vùng không hợp lệ và trường hợp hoàn tiền. Nếu checkout và biên lai khác nhau hợp lệ về thời điểm chốt phí, không được ép chúng dùng chung một phép tính theo trạng thái hiện tại.

Ví dụ test đặc tả trước refactoring:

| Ca kiểm thử | Dữ liệu | Kết quả dự kiến |
| --- | --- | --- |
| Phí vùng A | 1 dòng, giá 1.000, số lượng 1, vùng A | 1.100 |
| Phí vùng B | 1 dòng, giá 1.000, số lượng 1, vùng B | 1.200 |
| Nhiều dòng | 2 món: 300 × 2 và 400 × 1, vùng A | 1.100 |
| Biên làm tròn | Tổng trước phí = 15, vùng A | `Math.round(16.5) = 17` theo hành vi ví dụ |
| Nhất quán luồng | Cùng một đơn được checkout và xuất biên lai | Hai giá trị bằng nhau nếu hợp đồng yêu cầu |

Những test trên mô tả **hợp đồng giả định của ví dụ**; ở sản phẩm thật phải xác minh quy tắc tiền tệ, thời điểm chốt giá và làm tròn với chuyên gia nghiệp vụ trước khi dùng làm chuẩn.

## 5. Quy trình kiểm chứng trước khi refactor

```mermaid
flowchart TD
    A["1. Xác định tình huống thay đổi"] --> B["2. Ghi dấu hiệu và giả thuyết"]
    B --> C["3. Đọc luồng gọi, lịch sử và chỉ số"]
    C --> D{"Có đủ chứng cứ và tác động?"}
    D -- "Chưa" --> E["Ghi nhận, quan sát thêm hoặc giữ nguyên"]
    D -- "Có" --> F["4. Khóa hành vi bằng test"]
    F --> G["5. Refactor một bước nhỏ"]
    G --> H["6. Chạy test, so sánh hành vi và đánh giá thiết kế"]
    H --> I{"Đạt tiêu chí?"}
    I -- "Chưa" --> G
    I -- "Đạt" --> J["Ghi quyết định, phạm vi và trade-off"]
```

### Bước 1 — Chọn một thay đổi có thật

Nên xuất phát từ mục tiêu cụ thể: “bổ sung một mức giảm giá”, “sửa chính sách vận chuyển”, “đổi mẫu biên lai” hoặc “kiểm thử tính tiền độc lập với database”. Viết ra **hành vi phải giữ nguyên** và **tác động muốn giảm**. Chẳng hạn, sau refactoring, đổi một bảng phí chỉ cần sửa một nguồn quy tắc và chạy một tập test liên quan.

### Bước 2 — Ghi dấu hiệu theo mẫu có thể bác bỏ

Ví dụ: “Trong 4 lần sửa tính phí gần đây, cả `CheckoutService` và `ReceiptExporter` đều phải đổi cùng điều kiện vùng. Tôi nghi ngờ một quy tắc bị sao chép; nếu có sự khác biệt hợp lệ về thời điểm tính phí, giả thuyết bị bác bỏ.” Mẫu ghi nhận gồm **vị trí, biểu hiện, tác động dự kiến, bằng chứng cần thu thập và điều kiện bác bỏ**.

### Bước 3 — Thu thập bằng chứng từ nhiều góc

| Nguồn | Cách dùng | Giới hạn |
| --- | --- | --- |
| **Đọc luồng nghiệp vụ và call graph** | Xem ai sở hữu dữ liệu, luồng nào gọi cùng quy tắc, ranh giới I/O và transaction | Gọi nhiều hàm không đồng nghĩa phụ thuộc xấu |
| **Lịch sử commit/PR** | Tìm các file thường thay cùng một yêu cầu, lỗi hồi quy, thời gian review | Commit có thể gộp nhiều mục tiêu; đồng thay đổi chưa chứng minh quan hệ nhân quả |
| **Độ dài, độ phức tạp nhánh, coupling, cohesion** | Khoanh vùng hàm khó hiểu, lớp nhiều trách nhiệm, phụ thuộc quá dày | Ngưỡng phụ thuộc ngôn ngữ và miền bài toán; không có một con số đúng cho mọi nơi |
| **Phát hiện trùng lặp** | So sánh logic và quy tắc bị sao chép, kể cả khác tên biến | Giống cú pháp có thể khác ngữ nghĩa; khác cú pháp vẫn có thể trùng tri thức |
| **Test, lỗi thực tế, phản hồi nhóm** | Xác định thay đổi nào thường hỏng, khó cô lập hoặc cần dựng nhiều fixture | Thiếu test tự nó chưa đủ để kết luận mã có smell cụ thể |

Không cần thu đủ mọi loại số liệu. Thường chỉ cần một tình huống nghiệp vụ rõ ràng cùng vài bằng chứng độc lập đã đủ để ra quyết định có trách nhiệm. Nếu định dùng một ngưỡng như “hàm hơn 40 dòng”, hãy xem đó là **quy tắc rà soát nội bộ**, không phải định nghĩa Long Method.

### Bước 4 — Bảo vệ hành vi trước khi sửa

- Đọc unit test, integration test và các hợp đồng liên quan; bổ sung **characterization test** cho hành vi đang tồn tại nếu thiếu. Đừng coi hành vi hiện tại là đúng nghiệp vụ khi chưa xác nhận.
- Kiểm thử các nhánh và biên: giá trị rỗng, số lượng âm nếu được phép, lỗi dịch vụ ngoài, làm tròn, thứ tự tác dụng phụ, transaction và retry khi có liên quan.
- Ghi baseline cho đầu ra và các tác dụng phụ quan trọng. Nếu có API công khai, cân nhắc kiểm tra tương thích schema, status code và thông báo lỗi.

### Bước 5 — Refactor theo bước nhỏ, phù hợp với loại rủi ro

Một thay đổi nhỏ giúp phát hiện sớm bước nào làm sai hành vi. Có thể trích xuất tính toán thuần trước khi di chuyển trách nhiệm; giảm số tham số sau khi định hình ranh giới; chuyển quy tắc sang đối tượng hoặc policy phù hợp sau khi xác nhận người sở hữu. Không dùng chung một kỹ thuật cho mọi smell:

| Mục tiêu | Kỹ thuật ứng viên | Điều cần đề phòng |
| --- | --- | --- |
| Hiểu và test một chuỗi xử lý dài | Extract Function/Method | Hàm con bị chia vụn, chuyền trạng thái vòng quanh |
| Tách các lý do thay đổi trong một lớp | Extract Class, Move Method | Thêm quá nhiều lớp trung gian, phá invariant đang được quản lý tập trung |
| Loại bỏ tri thức nghiệp vụ trùng | Extract Function, policy/service chung | Gom những biến thể thật sự khác nhau, tạo nhiều cờ điều kiện |
| Đưa hành vi gần dữ liệu phù hợp | Move Method hoặc domain service | Làm data object ôm quá nhiều chính sách, tăng phụ thuộc vòng |
| Giảm số điểm phải cập nhật khi thay quy tắc | Encapsulate, đặt một nguồn quy tắc | Tạo “trung tâm vạn năng” thành nút thắt cổ chai |

### Bước 6 — Xác minh cả hành vi lẫn khả năng bảo trì

Chạy bộ test liên quan trước và sau mỗi bước có ý nghĩa; so sánh đầu ra, tác dụng phụ, điều kiện lỗi. Kiểm tra lại đường gọi của các thành phần đã chỉnh. Với mã nhạy cảm về hiệu năng hoặc đồng thời, đo lại đúng tải quan trọng. Sau đó đánh giá **mục tiêu thiết kế ban đầu**: thay một quy tắc còn phải sửa bao nhiêu nơi, test có cô lập hơn, dependency mới có hợp lý không? Số dòng giảm nhưng số trường hợp phải đồng bộ tăng là tín hiệu thiết kế có thể đã xấu đi.

## 6. Ưu tiên xử lý và trường hợp nên giữ nguyên

Không phải mọi dấu hiệu đều đáng refactor ngay. Có thể xếp mức ưu tiên bằng ba câu hỏi: **tác động ra sao nếu sai**, **thay đổi này có thường xuyên xảy ra không**, và **bằng chứng về nguyên nhân đã đủ chắc chưa**.

| Tình huống | Hành động hợp lý |
| --- | --- |
| Quy tắc đang thay thường xuyên, có lỗi cập nhật lệch, test được hành vi | Ưu tiên refactor nhỏ trong phạm vi yêu cầu đang làm |
| Mã hơi dài nhưng ổn định, tuyến tính, dễ kiểm thử và đọc hiểu | Giữ nguyên; chỉ đặt điểm theo dõi nếu có lý do |
| Hai đoạn giống nhau nhưng hai bộ phận nghiệp vụ có chính sách khác | Giữ riêng hoặc chỉ tách phần chung thật sự ổn định |
| Nghi ngờ Shotgun Surgery nhưng commit cũ gộp nhiều yêu cầu | Tách bằng chứng theo từng thay đổi trước khi tạo abstraction |
| Mã rủi ro cao nhưng gần như không có test | Ưu tiên làm rõ hợp đồng và bổ sung characterization test trước |

Tránh các kết luận như “cứ thấy `switch` là dùng polymorphism” hay “cứ có code lặp là DRY”. Một nhánh `switch` ngắn trên tập giá trị ổn định có thể dễ hiểu hơn hệ thống nhiều lớp; một chút lặp có thể giúp hai quy tắc phát triển độc lập.

## 7. Lộ trình tự học từ nhận diện đến kiểm chứng

Lộ trình dưới đây tăng dần từ phân tích một hàm tới tác động toàn hệ thống. Mỗi chặng có một **sản phẩm kiểm chứng được**, không chỉ là danh sách thuật ngữ để nhớ.

| Chặng | Trọng tâm | Bài thực hành | Sản phẩm mong đợi |
| --- | --- | --- | --- |
| **1. Quan sát** | Long Method, Duplicate Code | Đọc một luồng tính tiền, đánh dấu các bước và đoạn lặp | Bảng vị trí, dấu hiệu, các giả thuyết sơ bộ |
| **2. Trách nhiệm** | Large Class, Feature Envy | Vẽ nhóm phương thức theo dữ liệu và lý do thay đổi; hỏi hành vi thuộc ai | Sơ đồ trách nhiệm trước/sau, nêu ít nhất một trade-off |
| **3. Thay đổi xuyên module** | Shotgun Surgery, Divergent Change | Theo một yêu cầu qua nhiều file và vài PR liên quan | Danh sách điểm phải sửa và nguyên nhân phải đồng bộ |
| **4. Kiểm chứng** | Test, lịch sử, độ phức tạp, phụ thuộc | Tạo test baseline và xác minh giả thuyết bằng ít nhất hai nguồn bằng chứng | Báo cáo: bằng chứng ủng hộ, phản chứng, mức độ tin cậy |
| **5. Refactoring có kiểm soát** | Extract, Move, Encapsulate | Thực hiện một thay đổi nhỏ, chạy test trước/sau, so sánh | Diff có test PASS và lời giải thích vì sao thiết kế mới dễ sửa hơn |

### Mẫu ghi chú điều tra một smell

Sử dụng một phiếu ngắn cho mỗi ứng viên:

```text
Dấu hiệu:      Duplicate Code + nghi ngờ Shotgun Surgery
Vị trí:        CheckoutService, ReceiptExporter
Tình huống:    Đổi mức phí theo vùng
Giả thuyết:    Một quy tắc tính phí bị sao chép tại hai luồng
Bằng chứng:    Hai công thức tương đương; các lần đổi phí phải sửa cả hai
Phản chứng:    Biên lai có thể dùng phí tại thời điểm đặt hàng
Bảo vệ:       Test kết quả/rounding, test thời điểm chốt phí
Quyết định:    Chỉ gom nếu xác nhận cùng hợp đồng nghiệp vụ
Thành công:    Quy tắc có một nguồn sở hữu; test không đổi hành vi
```

## 8. Tự kiểm tra cách lập luận

**Tình huống A.** Một phương thức 120 dòng ánh xạ dữ liệu từ định dạng cũ sang định dạng mới, gần như không có nhánh, có đầy đủ test và hiếm khi đổi. Nó có phải Long Method cần refactor ngay không?

**Gợi ý:** Có thể đánh dấu để đọc nhưng chưa đủ căn cứ sửa. Hãy kiểm tra khả năng hiểu, ranh giới trách nhiệm và chi phí thay đổi thực tế. Tách thành nhiều hàm một dòng có thể làm luồng đọc kém hơn.

**Tình huống B.** Một lần cập nhật chính sách hoàn tiền phải sửa ba dịch vụ. Hai dịch vụ cùng tính số hoàn, dịch vụ còn lại chỉ thay câu chữ email. Có nên gom cả ba vào một lớp không?

**Gợi ý:** Trước hết xác nhận hai phép tính có cùng hợp đồng hay không. Câu chữ email là trách nhiệm trình bày; gom tất cả vào một lớp dễ tạo Large Class. Có thể chia sẻ chính sách hoàn tiền, còn email nhận kết quả đã tính.

**Tình huống C.** Một hàm truy cập sâu `customer.account.membership.level`, nhưng quy tắc giảm giá còn phụ thuộc campaign đang chạy và thị trường. Nên Move Method vào `Customer`?

**Gợi ý:** Chưa chắc. Nên đánh giá một `DiscountPolicy` hoặc dịch vụ miền để sở hữu quy tắc đa ngữ cảnh; tránh đẩy mọi phụ thuộc vào `Customer`. Feature Envy gợi ý xem lại vị trí trách nhiệm, không ép một đích đến cố định.

**Tình huống D.** Công cụ gắn nhãn 12 đoạn Duplicate Code, nhưng nhóm chỉ có thời gian xử lý một. Chọn đoạn nào?

**Gợi ý:** Ưu tiên đoạn biểu diễn cùng quy tắc nghiệp vụ, thường thay đổi, có nguy cơ cập nhật lệch và có thể bảo vệ bằng test. Số lượng dòng trùng chỉ giúp tìm kiếm ứng viên.

## Ghi nhớ

Một cách học code smell hiệu quả là luôn đi theo chuỗi **nhận diện → phát biểu giả thuyết → kiểm chứng bằng ngữ cảnh, test và chỉ số → chọn refactoring → so sánh trước/sau**. Long Method và Large Class hướng sự chú ý vào trách nhiệm; Duplicate Code vào tri thức lặp; Feature Envy vào quyền sở hữu hành vi; Shotgun Surgery vào chi phí thay đổi xuyên thành phần. Mục tiêu cuối cùng là **thay đổi phần mềm an toàn và dễ dự đoán hơn**, chứ không phải xóa hết những gì công cụ tô màu là “smell”.
