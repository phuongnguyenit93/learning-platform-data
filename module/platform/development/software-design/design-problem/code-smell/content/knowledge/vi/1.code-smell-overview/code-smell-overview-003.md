# Mối liên hệ giữa code smell, vấn đề thiết kế và chi phí thay đổi

Một tính năng có thể chạy đúng hôm nay nhưng rất tốn công sửa vào tháng sau. Ví dụ, yêu cầu “đổi mức giảm giá của khách hàng Gold từ 10% thành 12%” nghe có vẻ chỉ cần sửa một con số. Tuy nhiên, nếu cùng quy tắc được chép trong màn hình thanh toán, dịch vụ tạo hóa đơn và tác vụ gửi thông báo, nhóm phát triển phải tìm đúng mọi bản sao, sửa nhất quán, kiểm thử nhiều luồng và xử lý nguy cơ bỏ sót.

Tình huống này minh họa quan hệ giữa **code smell (dấu hiệu đáng nghi trong mã)**, **vấn đề thiết kế** và **chi phí thay đổi**. Code smell là điểm khởi đầu để điều tra, chứ tự nó chưa chứng minh mã sai. Vấn đề thiết kế nằm ở cách trách nhiệm và phụ thuộc được phân bổ; chi phí thay đổi là hậu quả có thể quan sát khi yêu cầu mới đi qua cấu trúc đó.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt code smell, vấn đề thiết kế và lỗi chức năng; giải thích mối liên hệ nhưng không đánh đồng ba khái niệm.
- Nhận diện các tín hiệu thường gặp như **Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery**, đồng thời nêu được giả thuyết thiết kế phía sau chúng.
- Phân tích vì sao một thay đổi có thể tốn thời gian đọc hiểu, chỉnh sửa, kiểm thử, phối hợp và khắc phục lỗi.
- Dùng ngữ cảnh nghiệp vụ, lịch sử thay đổi, phép đo và test để quyết định khi nào cần refactoring, chọn kỹ thuật phù hợp và đánh giá kết quả.

## 2. Ba khái niệm khác nhau nhưng liên quan

### 2.1. Code smell: dấu hiệu cần đặt câu hỏi

**Code smell** là đặc điểm trong mã khiến người đọc nghi ngờ cấu trúc có thể gây khó khăn cho việc hiểu, kiểm thử, mở rộng hoặc bảo trì. Chẳng hạn, một phương thức rất dài, một lớp đảm nhiệm nhiều việc, hay nhiều đoạn logic giống hệt nhau đều đáng xem xét.

Tuy nhiên, smell **không đồng nghĩa với bug**. Một phương thức dài có thể vẫn cho kết quả đúng; một đoạn mã lặp có thể là chủ ý vì hai nghiệp vụ phải phát triển độc lập. Chỉ nhìn số dòng hoặc tên smell chưa đủ để yêu cầu sửa mã.

### 2.2. Vấn đề thiết kế: nguyên nhân cấu trúc cần kiểm chứng

**Vấn đề thiết kế** xuất hiện khi cách chia trách nhiệm, ranh giới module, mô hình dữ liệu hoặc quan hệ phụ thuộc không còn phù hợp với các lý do thay đổi thực tế. Các biểu hiện thường gặp là:

- **Cohesion (tính gắn kết) thấp:** một lớp chứa các trách nhiệm ít liên quan; các thành phần của lớp thay đổi vì các lý do khác nhau.
- **Coupling (mức phụ thuộc) cao:** sửa một quy tắc buộc nhiều module biết chi tiết triển khai của nhau.
- **Thiếu đóng gói:** một quy tắc nghiệp vụ nằm rải rác ở nhiều nơi thay vì thuộc về nơi có trách nhiệm rõ ràng.
- **Trừu tượng hóa không phù hợp:** tách quá vụn hoặc gom quá nhiều khiến người sửa phải lần theo nhiều tầng mới hiểu hành vi.

Thiết kế tốt không có nghĩa là luôn ít lớp, ít dòng hoặc ít phụ thuộc nhất. Mục tiêu là đặt các phần **có cùng lý do thay đổi** gần nhau và tạo ranh giới đủ rõ để hạn chế tác động lan truyền.

### 2.3. Chi phí thay đổi: những gì nhóm thực sự phải bỏ ra

**Chi phí thay đổi** gồm công sức và rủi ro để đưa một yêu cầu từ lúc hiểu vấn đề đến khi thay đổi hoạt động an toàn. Có thể chia thành:

| Thành phần chi phí | Câu hỏi thực tế |
| --- | --- |
| Đọc hiểu và truy vết | Phải mở bao nhiêu nơi, hỏi bao nhiêu người để biết quy tắc đang nằm ở đâu? |
| Chỉnh sửa | Cần thay bao nhiêu phần, và có phải giữ chúng nhất quán không? |
| Kiểm thử, tích hợp | Bao nhiêu trường hợp và hệ thống liên quan cần được xác minh? |
| Phối hợp và review | Có cần nhiều nhóm, chủ sở hữu hoặc đợt triển khai cùng tham gia? |
| Làm lại và xử lý sự cố | Nếu sửa thiếu hoặc sai, chi phí khắc phục kỳ vọng lớn đến đâu? |

Vì vậy, đếm số dòng code thay đổi không phản ánh đầy đủ chi phí. Đổi một dòng trong quy tắc dùng chung có thể kéo theo nhiều phép kiểm chứng; ngược lại, thêm nhiều dòng trong một module cô lập có thể tương đối an toàn.

### 2.4. Quan hệ giữa ba khái niệm

~~~mermaid
flowchart TD
    A["Code smell được quan sát"] --> B["Đặt giả thuyết về thiết kế"]
    B --> C["Kiểm chứng bằng ngữ cảnh, lịch sử thay đổi và test"]
    C --> D{"Có vấn đề thiết kế ảnh hưởng đến thay đổi?"}
    D -->|"Có"| E["Trách nhiệm phân tán hoặc phụ thuộc không phù hợp"]
    E --> F["Tăng công đọc hiểu, sửa, kiểm thử và rủi ro"]
    D -->|"Chưa đủ bằng chứng"| G["Theo dõi, giữ nguyên hoặc điều tra thêm"]
    F --> H["Cân nhắc refactoring theo lợi ích và chi phí"]
~~~

Sơ đồ là **quy trình suy luận**, không phải quy luật “cứ có smell là chi phí sẽ tăng”. Chiều ngược lại cũng quan trọng: khi một thay đổi liên tục đụng đến nhiều nơi hoặc hay sinh lỗi, hãy tìm các smell làm manh mối để hiểu cấu trúc đang cản trở nhóm ở đâu.

## 3. Năm code smell thường gặp và rủi ro thiết kế

| Code smell | Dấu hiệu dễ thấy | Giả thuyết về vấn đề thiết kế | Cách chi phí thay đổi có thể tăng |
| --- | --- | --- | --- |
| **Long Method** | Một phương thức gồm nhiều nhánh, bước xử lý và biến tạm; khó nắm toàn bộ luồng | Phương thức gánh nhiều mức trừu tượng hoặc nhiều trách nhiệm | Khó xác định điểm sửa, tăng số nhánh phải kiểm thử và nguy cơ ảnh hưởng hành vi không liên quan |
| **Large Class** | Một lớp có nhiều nhóm field, method hoặc phụ thuộc ít liên quan | Thiếu ranh giới trách nhiệm; nhiều lý do thay đổi cùng tụ trong một lớp | Nhiều thành viên phải hiểu chung lớp, review phức tạp, dễ tạo xung đột sửa đổi |
| **Duplicate Code** | Cùng logic hoặc quy tắc xuất hiện ở nhiều vị trí | Một tri thức nghiệp vụ đang có nhiều nguồn sự thật | Dễ sửa thiếu bản sao; cùng một yêu cầu phát sinh nhiều điểm sửa và test |
| **Feature Envy** | Một method truy cập dày đặc dữ liệu/hành vi của đối tượng khác | Hành vi có thể thuộc về đối tượng đang bị “hỏi” quá nhiều; đóng gói chưa hợp lý | Khi cấu trúc đối tượng kia đổi, nhiều nơi sử dụng phải sửa theo |
| **Shotgun Surgery** | Một thay đổi nghiệp vụ nhỏ thường buộc chỉnh nhiều lớp hoặc file | Một trách nhiệm đang bị phân tán qua nhiều module | Tốn công truy vết, phối hợp, đồng bộ và kiểm thử xuyên biên giới module |

Các smell có thể **cùng xuất hiện và cùng bắt nguồn từ một vấn đề**. Ví dụ, quy tắc chiết khấu bị sao chép là Duplicate Code; nếu lần nào đổi quy tắc cũng phải sửa năm module, nhóm còn quan sát thấy Shotgun Surgery. Việc gắn hai nhãn không có nghĩa có hai nguyên nhân độc lập.

Ngược lại, **một smell có thể có nhiều lời giải thích**. Long Method có thể là một thuật toán tuần tự rõ ràng, hoặc là nhiều trách nhiệm trộn lẫn. Feature Envy có thể cho thấy method nên chuyển chỗ, nhưng cũng có thể là một dịch vụ điều phối cần kết hợp nhiều đối tượng. Cần xác định các lý do thay đổi trước khi kết luận.

## 4. Ví dụ xuyên suốt: thay đổi quy tắc giảm giá

Giả sử hệ thống thương mại điện tử có một quy tắc chung: khách hàng Gold được giảm 10% trên tổng tiền hàng. Cả màn hình thanh toán và hóa đơn đều phải dùng **cùng một số tiền phải trả**. Để ví dụ dễ theo dõi, số tiền được biểu diễn bằng **số nguyên đơn vị xu**; đơn hàng có tổng tiền không âm, và quy tắc làm tròn đã thống nhất.

### 4.1. Trước khi cải thiện: quy tắc bị nhân bản

~~~ts
// Kiểu dữ liệu dùng chung trong ví dụ
type Order = {
  subtotalCents: number;
  customerTier: "regular" | "gold";
};

// checkout.ts
function checkoutAmount(order: Order): number {
  const discount = order.customerTier === "gold"
    ? Math.round(order.subtotalCents * 0.1)
    : 0;
  return order.subtotalCents - discount;
}

// invoice.ts
function invoiceAmount(order: Order): number {
  const discount = order.customerTier === "gold"
    ? Math.round(order.subtotalCents * 0.1)
    : 0;
  return order.subtotalCents - discount;
}
~~~

Ở thời điểm hiện tại, cả hai hàm đều đúng. Nhưng nếu chính sách đổi từ 10% sang 12%, người sửa phải biết và cập nhật cả hai. Nếu chỉ sửa checkout, khách hàng có thể thấy số tiền trên hóa đơn khác số đã thanh toán.

Phân tích theo ba lớp:

1. **Smell quan sát được:** hai hàm chứa đoạn tính chiết khấu giống nhau (Duplicate Code); thay đổi chính sách phải sửa nhiều nơi (dấu hiệu Shotgun Surgery).
2. **Giả thuyết thiết kế:** chính sách giảm giá dùng chung chưa có nơi sở hữu rõ ràng; các luồng trình bày đang tự triển khai cùng một quy tắc.
3. **Chi phí phát sinh:** phải tìm mọi bản sao, sửa cùng lúc, review các luồng liên quan và kiểm thử tính nhất quán. Rủi ro bỏ sót tăng khi số bản sao hoặc số nhóm tham gia tăng.

Trước khi refactor, cần xác nhận với nghiệp vụ rằng checkout và hóa đơn thực sự **chia sẻ một quy tắc**. Nếu một bên là số tạm tính còn bên kia phải áp dụng quy định pháp lý khác, ép cả hai dùng một hàm có thể tạo coupling sai.

### 4.2. Refactoring phù hợp: một nơi nắm giữ quy tắc

Khi đã xác nhận quy tắc chung, có thể dùng **Extract Function** để tập trung cách tính. Hai điểm gọi vẫn giữ trách nhiệm riêng, nhưng dựa trên cùng một nguồn sự thật.

~~~ts
type Order = {
  subtotalCents: number;
  customerTier: "regular" | "gold";
};

// pricing.ts: nơi sở hữu chính sách giá trong ví dụ
function discountCentsFor(order: Order): number {
  if (order.customerTier !== "gold") return 0;
  return Math.round(order.subtotalCents * 0.1);
}

function payableCentsFor(order: Order): number {
  return order.subtotalCents - discountCentsFor(order);
}

// checkout.ts
function checkoutAmount(order: Order): number {
  return payableCentsFor(order);
}

// invoice.ts
function invoiceAmount(order: Order): number {
  return payableCentsFor(order);
}
~~~

Trong dự án thực tế, hai nơi gọi sẽ import hàm từ module chính sách giá; chúng được đặt chung trong khối mã để minh họa luồng phụ thuộc. Khi yêu cầu đổi mức giảm giá, điểm sửa về **quy tắc** nằm trong hàm **discountCentsFor**, trong khi checkout và invoice vẫn có thể phát triển những trách nhiệm riêng.

Test hành vi nên được viết hoặc xác nhận **trước** khi di chuyển mã:

~~~ts
import assert from "node:assert/strict";

assert.equal(
  payableCentsFor({ subtotalCents: 10_000, customerTier: "gold" }),
  9_000
);
assert.equal(
  payableCentsFor({ subtotalCents: 10_000, customerTier: "regular" }),
  10_000
);
~~~

Hai assertion trên chỉ minh họa các trường hợp cơ bản. Khi áp dụng thực tế cần kiểm tra thêm quy tắc làm tròn, giá trị biên, dữ liệu không hợp lệ nếu hệ thống có thể nhận chúng, và kiểm thử tích hợp để chắc rằng checkout và invoice tiếp tục hiển thị đúng. **Refactoring giữ nguyên hành vi**; việc đổi mức chiết khấu từ 10% sang 12% là một thay đổi nghiệp vụ riêng, có test kỳ vọng mới.

### 4.3. Thiết kế đã cải thiện như thế nào?

Refactoring này không chỉ giảm số dòng lặp. Nó làm rõ rằng **chính sách giảm giá** là một trách nhiệm độc lập với **hiển thị thanh toán** và **phát hành hóa đơn**. Lợi ích kỳ vọng là giảm số điểm phải sửa khi chính sách chung thay đổi, bớt nguy cơ không nhất quán và giúp test chính sách tại một ranh giới dễ tìm.

Tuy nhiên, nếu module **pricing.ts** về sau gom mọi loại thuế, vận chuyển, coupon và kế toán không cùng lý do thay đổi, nó có thể trở thành **Large Class/Large Module** mới. Một refactoring hữu ích cần tiếp tục tôn trọng ranh giới trách nhiệm, không đơn thuần dồn mọi thứ vào một tiện ích chung.

## 5. Vì sao smell có thể làm chi phí thay đổi tăng?

### 5.1. Chi phí đọc hiểu và phạm vi tác động

Với **Long Method**, người sửa có thể phải hiểu hàng loạt nhánh điều kiện mới dám thay một bước nhỏ. Với **Feature Envy**, người sửa phải lần theo trạng thái của đối tượng khác để biết điều kiện nào giữ đúng. Khi thông tin và trách nhiệm nằm xa nơi thực hiện hành vi, lượng ngữ cảnh cần giữ trong đầu tăng lên.

Khái niệm hữu ích ở đây là **phạm vi tác động (change impact)**: những thành phần có thể phải sửa hoặc xác minh vì một yêu cầu. Phạm vi lớn không mặc nhiên là xấu; một thay đổi giao thức công khai có thể hợp lý khi chạm nhiều client. Vấn đề xuất hiện khi một thay đổi *về bản chất chỉ thuộc một trách nhiệm* lại lan ra nhiều nơi do thiết kế.

### 5.2. Chi phí kiểm thử và rủi ro hồi quy

Khi logic lặp hoặc phụ thuộc chéo, mỗi điểm sửa có thể tạo một trường hợp sai khác. Việc kiểm thử không chỉ phụ thuộc vào số file được sửa mà còn vào **hành vi có thể bị ảnh hưởng**: điều kiện, dữ liệu dùng chung, side effect, hợp đồng API và thứ tự chạy. Một method dài có nhiều nhánh có thể làm tăng số đường đi cần bao phủ, nhưng số dòng **không tự động bằng** độ phức tạp kiểm thử.

### 5.3. Chi phí phối hợp và tốc độ phản hồi

**Large Class** hoặc **Shotgun Surgery** có thể khiến nhiều người cùng sửa một vùng mã, dẫn đến review khó và merge conflict. Một trách nhiệm trải qua nhiều nhóm cũng làm tăng công trao đổi và chờ xác nhận. Ngược lại, việc chia thành nhiều module độc lập chỉ có ích nếu ranh giới đó phù hợp cách các trách nhiệm cùng thay đổi.

### 5.4. Mô hình chi phí đơn giản

Ta có thể dùng mô hình tư duy, không coi đây là phép đo chính xác:

\[
C_{\text{change}} \approx C_{\text{understand}} + C_{\text{edit}} +
C_{\text{verify}} + C_{\text{coordinate}} + E(C_{\text{rework}})
\]

Trong đó \(E(C_{\text{rework}})\) là chi phí kỳ vọng của sửa lại hoặc khắc phục sự cố, có xét đến xác suất xảy ra. Các đại lượng có thể đo bằng giờ công, hoặc quy đổi sang chi phí nếu nhóm có cách tính nhất quán.

Ví dụ **giả định**, với một loại yêu cầu thay đổi lặp lại:

| Hoạt động | Trước khi cải thiện | Sau khi cải thiện |
| --- | ---: | ---: |
| Tìm và hiểu các nơi chứa quy tắc | 2 giờ | 1 giờ |
| Sửa mã | 3 giờ | 1 giờ |
| Kiểm thử và xác minh | 3 giờ | 2 giờ |
| Review, phối hợp | 1 giờ | 1 giờ |
| **Tổng cho một lần thay đổi** | **9 giờ** | **5 giờ** |

Như vậy, mỗi lần thay đổi **có thể** tiết kiệm 4 giờ trong giả định này. Nhưng refactoring cũng tốn chi phí ban đầu và có rủi ro. Nếu refactoring và kiểm chứng tốn tổng cộng 12 giờ, phải có khoảng **ba lần thay đổi tương tự** để hòa vốn theo mô hình đơn giản; từ lần thứ tư mới bắt đầu có lợi ích ròng. Khi xác suất có các lần thay đổi tiếp theo thấp, kết quả kinh tế có thể khác hẳn.

Các con số chỉ để minh họa cách đặt câu hỏi, không phải định mức chung cho code smell. Trong hệ thống thực, cần tính cả mức độ nghiêm trọng của sự cố, độ tin cậy của test, thời gian đến khi có lợi ích và chi phí duy trì trừu tượng mới.

## 6. Kiểm chứng code smell bằng dữ kiện

Để tránh sửa mã theo cảm giác, hãy biến mỗi smell thành **giả thuyết có thể kiểm chứng**. Ví dụ: “Quy tắc ưu đãi bị phân tán nên mỗi lần đổi chính sách nhóm phải sửa nhiều module và dễ bỏ sót”. Sau đó tìm bằng chứng thích hợp.

| Nguồn bằng chứng | Có thể quan sát gì? | Giới hạn cần nhớ |
| --- | --- | --- |
| Yêu cầu và ngữ cảnh nghiệp vụ | Những phần nào thực sự phải thay đổi cùng một lý do; ranh giới trách nhiệm nào có ý nghĩa | Hai đoạn code trông giống nhau có thể thuộc hai chính sách khác nhau |
| Lịch sử commit/PR | Những file hay được sửa cùng nhau vì **cùng một yêu cầu**; các lần phải sửa bổ sung | File cùng xuất hiện trong commit không đủ để kết luận có coupling xấu |
| Chỉ số cấu trúc | Độ dài method, độ phức tạp nhánh, số phụ thuộc, mức lặp code | Ngưỡng số học chỉ giúp ưu tiên nơi xem xét, không phải bằng chứng kết tội |
| Dữ liệu vận hành và quá trình | Thời gian hoàn thành thay đổi, lỗi hồi quy, thời gian review, số lần phải sửa lại | Bị ảnh hưởng bởi quy mô yêu cầu, con người, quy trình và chất lượng test |
| Test và thử nghiệm thay đổi nhỏ | Hành vi hiện tại có được bảo vệ không; tách trách nhiệm có giảm phạm vi tác động không | Test xanh chưa chứng minh mọi hành vi đều được bao phủ |

Một cách điều tra có tính thực dụng:

1. **Chọn tình huống thay đổi thật.** Tìm một yêu cầu gần đây gây sửa nhiều nơi hoặc mất nhiều thời gian; mô tả rõ một quy tắc nghiệp vụ đang thay đổi.
2. **Xác định điểm đau.** Phân biệt thời gian đọc hiểu, sửa, kiểm thử và chờ phối hợp. Chỉ rõ phần khó khăn nào đến từ cấu trúc mã.
3. **Nêu giả thuyết thiết kế.** Chẳng hạn “nhiều bản sao của cùng chính sách” hoặc “class đang gánh ba trách nhiệm có lịch thay đổi khác nhau”.
4. **Đối chiếu bằng chứng.** Đọc các ca sử dụng và lịch sử thay đổi; kiểm tra test bảo vệ hành vi; xem có tình huống nào bác bỏ giả thuyết không.
5. **Ước lượng lợi ích so với rủi ro.** Nếu có thay đổi sắp tới và ranh giới mới hợp lý, refactor từng bước; nếu bằng chứng yếu, ghi nhận và theo dõi thay vì chỉnh cơ học.

Ví dụ, phương thức 120 dòng chưa chắc cần tách nếu nó mô tả một phép biến đổi tuyến tính, ổn định, dễ đọc và có test rõ ràng. Ngược lại, phương thức 40 dòng vừa gọi API, vừa định giá, vừa ghi dữ liệu có thể chứa nhiều lý do thay đổi và đáng xem xét hơn.

## 7. Từ giả thuyết thiết kế đến kỹ thuật refactoring

**Refactoring** là thay đổi cấu trúc bên trong để mã dễ hiểu và dễ sửa hơn **trong khi vẫn giữ hành vi quan sát được**. Chọn kỹ thuật theo **vấn đề được xác nhận**, không chọn chỉ vì thấy tên smell.

| Khi đã xác nhận vấn đề | Kỹ thuật có thể phù hợp | Cần kiểm tra sau khi sửa |
| --- | --- | --- |
| Long Method trộn các bước có tên và trách nhiệm rõ ràng | **Extract Method/Function**, đơn giản hóa điều kiện, tách bước ở mức trừu tượng hợp lý | Tên các bước dễ hiểu hơn; luồng, side effect và kết quả giữ nguyên |
| Large Class chứa các nhóm trách nhiệm đổi vì lý do khác nhau | **Extract Class**, chuyển method/field sang đối tượng chịu trách nhiệm | Ranh giới mới có cohesion tốt; không tạo chuỗi chuyển tiếp khó lần theo |
| Duplicate Code là cùng một tri thức nghiệp vụ | **Extract Function/Module**, dùng chung policy hoặc abstraction phù hợp | Các nơi gọi thực sự chia sẻ chính sách; không ép hai nghiệp vụ độc lập vào một quy tắc |
| Feature Envy do hành vi đặt sai nơi | **Move Method**, **Extract Class** hoặc thêm phương thức mang ý nghĩa nghiệp vụ vào đối tượng sở hữu dữ liệu | Giảm việc lộ chi tiết nội bộ; tránh tạo vòng phụ thuộc hoặc đối tượng quá tải |
| Shotgun Surgery do một trách nhiệm phân tán | **Move Method/Field**, đóng gói quy tắc hoặc tổ chức lại module theo lý do thay đổi | Cùng một thay đổi đi qua ít nơi hơn mà vẫn giữ được các tích hợp cần thiết |

**Extract Method** có thể làm Long Method ngắn lại nhưng chưa xử lý đúng vấn đề nếu các method mới vẫn cùng gánh nhiều trách nhiệm. Tương tự, gom Duplicate Code vào một “utility” dùng chung rộng khắp có thể làm hệ thống phụ thuộc chéo mạnh hơn. Thước đo quan trọng là mức độ rõ ràng của **quyền sở hữu hành vi** và tác động của những thay đổi sau đó.

### Trình tự refactoring an toàn

1. Mô tả hành vi hiện tại và các bất biến cần giữ: đầu vào, đầu ra, ngoại lệ, side effect, hợp đồng với module khác.
2. Bổ sung hoặc xác nhận **characterization test** cho những hành vi đang tồn tại, đặc biệt ở các nhánh và điểm tích hợp rủi ro.
3. Thực hiện một bước nhỏ như trích xuất hàm hoặc di chuyển trách nhiệm; tránh trộn chung thay đổi nghiệp vụ vào cùng bước.
4. Chạy test phù hợp, so sánh hành vi, review luồng phụ thuộc và tiếp tục bước tiếp theo khi bằng chứng đủ.
5. Ở các thay đổi kế tiếp, theo dõi số điểm sửa, thời gian hiểu mã và lỗi hồi quy để đánh giá giả thuyết ban đầu.

Nếu test còn thiếu và hệ thống rủi ro cao, công việc đầu tiên có thể là **xây dựng khả năng kiểm chứng**. Không có lý do để xem mọi refactoring là an toàn chỉ vì nó được đặt tên là “dọn mã”.

## 8. Những trường hợp không nên refactor máy móc

- **Trùng cú pháp nhưng khác lý do thay đổi:** tính chiết khấu thử nghiệm và chiết khấu theo hợp đồng có thể đang giống nhau hôm nay nhưng sẽ thay đổi độc lập. Gộp chúng quá sớm gây phụ thuộc giả.
- **Chức năng ổn định, ít thay đổi:** cải tổ một vùng mã cũ khó kiểm thử có thể tốn nhiều hơn lợi ích kỳ vọng, nhất là khi không có yêu cầu mới liên quan.
- **Phụ thuộc bắt buộc theo hệ thống:** đổi một public API có thể cần cập nhật nhiều consumer; không thể kết luận Shotgun Surgery xấu chỉ từ số repository có thay đổi.
- **Tách nhỏ làm mất mạch đọc:** chia một quy trình rõ ràng thành quá nhiều hàm một dòng có thể làm người đọc phải chuyển qua lại liên tục.
- **Tối ưu một chỉ số đơn lẻ:** giảm line count hay cyclomatic complexity không chắc giảm thời gian hoàn thành yêu cầu hoặc lỗi thực tế.

Vì vậy, thay vì đặt mục tiêu “xóa hết smell”, hãy hỏi: **“Cấu trúc hiện tại làm khó loại thay đổi nào, bằng chứng ở đâu, và thiết kế mới sẽ giảm phần chi phí nào?”**

## 9. Khung áp dụng khi bảo trì một module

Khi gặp một đoạn mã đáng nghi, có thể ghi chú ngắn theo khuôn sau để nhóm cùng ra quyết định:

| Câu hỏi | Ví dụ với chính sách giảm giá |
| --- | --- |
| Smell quan sát được là gì? | Duplicate Code ở checkout và invoice; thay đổi quy tắc đòi sửa cả hai |
| Vấn đề thiết kế nghi ngờ là gì? | Không có nơi sở hữu chính sách tính giá chung |
| Loại thay đổi nào bị ảnh hưởng? | Điều chỉnh mức và điều kiện giảm giá Gold |
| Bằng chứng nào ủng hộ/bác bỏ? | Hai luồng dùng cùng quy tắc; lịch sử PR cho thấy từng sửa cả hai; nghiệp vụ xác nhận số tiền phải khớp |
| Chi phí cụ thể nằm ở đâu? | Tìm bản sao, sửa đồng bộ, kiểm thử nhiều luồng, nguy cơ lệch số tiền |
| Giải pháp nhỏ nhất có ích là gì? | Trích xuất chính sách giá dùng chung, giữ giao diện các luồng |
| Làm sao chứng minh không đổi hành vi? | Test số tiền trả cho từng hạng khách, ca làm tròn và test tích hợp |
| Khi nào biết giải pháp có giá trị? | Những lần đổi chính sách tiếp theo cần ít điểm sửa hơn, giảm lỗi không nhất quán |

Không cần điền bảng này cho mọi hàm. Nó đặc biệt có ích khi nhóm đang cân nhắc một refactoring đáng kể, có nhiều cách tổ chức trách nhiệm, hoặc cần giải thích vì sao một smell đáng ưu tiên hơn các smell khác.

## 10. Ghi nhớ

**Code smell là tín hiệu; vấn đề thiết kế là giả thuyết về nguyên nhân; chi phí thay đổi là hệ quả cần kiểm chứng bằng công việc thực tế.** Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery giúp định hướng nơi cần điều tra nhưng không tự cung cấp kết luận.

Khi các thành phần được tổ chức theo trách nhiệm và lý do thay đổi, nhóm thường dễ khoanh vùng, sửa và kiểm thử các yêu cầu hơn. Refactoring tạo giá trị khi nó làm rõ cấu trúc đó với chi phí và rủi ro hợp lý, trong khi test bảo vệ hành vi hiện tại. Quyết định đúng dựa trên ngữ cảnh và bằng chứng, không dựa trên việc đếm smell hay rút ngắn mã bằng mọi giá.
