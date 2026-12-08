# Phân biệt triệu chứng quan sát được với nguyên nhân thiết kế phía sau

> **Chương:** Tổng quan Code Smell  
> **Trọng tâm:** Đọc dấu hiệu trong mã nguồn như một lời mời điều tra, xác định cơ chế thiết kế gây khó bảo trì và chỉ chọn refactoring sau khi có bằng chứng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **triệu chứng quan sát được** (code smell), **tác động lên việc phát triển**, **giả thuyết nguyên nhân** và **nguyên nhân đã được kiểm chứng**.
2. Giải thích vì sao Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery không tự động đồng nghĩa với một lỗi thiết kế cụ thể.
3. Sử dụng ngữ cảnh nghiệp vụ, đường đi dữ liệu, lịch sử thay đổi, test và chỉ số mã nguồn để kiểm tra các giả thuyết cạnh tranh.
4. Chọn hướng refactoring theo trách nhiệm và lý do thay đổi; đánh giá kết quả bằng hành vi được bảo toàn và chi phí sửa đổi thực tế.

## 1. Code smell là dấu hiệu, không phải kết luận

Trong thiết kế phần mềm, **code smell** là dấu hiệu trong cấu trúc mã nguồn gợi ý rằng khả năng hiểu, sửa đổi, kiểm thử hoặc mở rộng *có thể* đang gặp rủi ro. Smell không nhất thiết là bug: chương trình vẫn có thể trả kết quả đúng. Smell cũng không đủ để kết luận có thiết kế sai: một phương thức dài nhưng thực hiện thuật toán tuyến tính, ổn định và dễ kiểm thử có thể ít rủi ro hơn một hệ thống gồm hàng chục lớp trừu tượng không cần thiết.

Khi đọc mã nguồn, hãy giữ riêng bốn lớp thông tin:

| Lớp | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Quan sát/triệu chứng** | Ta nhìn thấy điều gì có thể kiểm tra lại? | Phương thức tính giá có 180 dòng và truy cập nhiều thuộc tính của khách hàng. |
| **Tác động** | Khi bảo trì, điều gì thực sự trở nên khó hoặc dễ sai? | Một thay đổi về giảm giá đòi hỏi sửa cả API, báo cáo và email; test liên quan dễ vỡ. |
| **Giả thuyết nguyên nhân** | Cơ chế phân chia trách nhiệm nào có thể giải thích hiện tượng? | Quy tắc định giá bị phân tán; lớp điều phối đang chứa chính sách nghiệp vụ. |
| **Nguyên nhân được củng cố bằng chứng** | Dữ liệu nào phân biệt giả thuyết này với giải thích khác? | Các commit thay đổi chính sách đều chạm cùng các nơi tính giá; test cho thấy ba nơi đang tự tính khác nhau. |

Ví dụ, câu “phương thức này quá dài vì thiết kế sai” trộn quan sát với kết luận. Câu kiểm chứng được hơn là: “phương thức dài, chứa cả kiểm tra đầu vào, quy tắc giảm giá và lưu đơn; ba nhóm logic thay đổi theo ba yêu cầu khác nhau trong lịch sử. Có thể lớp này đang gánh nhiều trách nhiệm”. Đây là **giả thuyết**, cho đến khi khảo sát bối cảnh và hậu quả.

~~~mermaid
flowchart LR
    A["Triệu chứng quan sát được"] --> B["Giả thuyết về nguyên nhân"]
    B --> C["Tìm bằng chứng và phản chứng"]
    C --> D{"Giả thuyết đủ mạnh?"}
    D -- "Chưa" --> B
    D -- "Có" --> E["Chọn refactoring theo trách nhiệm"]
    E --> F["Giữ hành vi, đo lại chi phí thay đổi"]
~~~

**Nguyên tắc:** Một smell là *tín hiệu cần điều tra*, không phải lệnh “phải trích xuất phương thức”, “phải tách lớp” hay “phải áp dụng design pattern”.

## 2. Một triệu chứng có thể có nhiều nguyên nhân

Năm code smell phổ biến trong module này minh họa rõ sự khác nhau giữa cái nhìn thấy và cơ chế phía sau.

| Triệu chứng | Có thể quan sát bằng | Những nguyên nhân **có thể** xảy ra | Điều cần kiểm chứng trước khi sửa |
| --- | --- | --- | --- |
| **Long Method** | Phương thức nhiều dòng, nhiều nhánh, nhiều biến tạm. | Trộn các bước có lý do thay đổi khác nhau; thuật toán vốn phức tạp; thiếu phép trừu tượng diễn đạt ý nghĩa. | Các khối code có mục tiêu riêng không? Có thường thay đổi độc lập không? Có thể đặt tên cho từng bước mà không làm mất luồng đọc không? |
| **Large Class** | Lớp nhiều phương thức, thuộc tính, phụ thuộc hoặc nhóm chức năng. | Nhiều trách nhiệm bị gom; một đối tượng miền có phạm vi lớn hợp lý; sinh mã tự động; lớp điều phối tích hợp. | Những nhóm phương thức dùng chung trạng thái nào? Nhóm nào thay đổi cùng nhau? Tách lớp có tạo thêm phụ thuộc vòng hoặc rò rỉ dữ liệu không? |
| **Duplicate Code** | Các đoạn lặp cấu trúc, phép tính, điều kiện hay chuỗi thao tác. | Cùng một quy tắc được sao chép; trùng cú pháp nhưng khác ngữ nghĩa; hai biến thể nghiệp vụ đang phát triển độc lập. | Hai nơi có **cùng lý do thay đổi** không? Chúng có cùng quy tắc làm tròn, lỗi và ngoại lệ không? |
| **Feature Envy** | Phương thức liên tục lấy dữ liệu từ một đối tượng khác để tự quyết định. | Hành vi đặt sai nơi; thiếu API miền; dịch vụ phối hợp nhiều đối tượng đúng chức năng. | Ai sở hữu bất biến và chính sách? Nếu chuyển hành vi, đối tượng nhận có đủ dữ liệu và trách nhiệm không? |
| **Shotgun Surgery** | Một yêu cầu nhỏ khiến nhiều file/lớp phải sửa phối hợp. | Chính sách bị phân tán; dữ liệu/phụ thuộc xuyên nhiều tầng; hoặc thay đổi thật sự liên quan nhiều mô-đun. | Các file có bị sửa vì **cùng một quyết định nghiệp vụ** không? Có nơi nào đang tính lại cùng một quy tắc? |

### 2.1. Long Method không luôn bắt nguồn từ cùng một vấn đề

Một hàm xử lý parser dài có thể mô tả một máy trạng thái chặt chẽ; tách quá nhỏ sẽ làm đứt mạch theo dõi. Trái lại, một hàm checkout dài vì vừa tính thuế, áp mã giảm giá, gửi thông báo và lưu cơ sở dữ liệu thường chứa nhiều trách nhiệm có vòng đời khác nhau. Cả hai đều có thể bị công cụ báo “Long Method”, nhưng hướng xử lý khác nhau:

- Với thuật toán thống nhất: ưu tiên làm rõ tên biến, nhánh điều kiện, bảng trạng thái và test tình huống biên; chỉ dùng **Extract Method** ở đoạn có ý nghĩa rõ.
- Với trách nhiệm bị trộn: tìm ranh giới chính sách và phối hợp; có thể dùng **Extract Class**, **Move Method** hoặc tạo đối tượng miền phù hợp.

**Dấu hiệu dài bao nhiêu dòng không quyết định nguyên nhân.** Số dòng giúp ưu tiên xem xét, không chứng minh có một trách nhiệm sai.

### 2.2. Duplicate Code không luôn là một quy tắc chung

Hai màn hình cùng có đoạn “nhân số tiền với tỷ lệ, rồi làm tròn” trông giống nhau. Nhưng một nơi tính tiền thanh toán, nơi kia tính số liệu báo cáo kế toán. Nếu chính sách thanh toán làm tròn ở từng dòng hàng còn báo cáo làm tròn ở tổng, gom chúng vào một hàm dùng chung chỉ vì giống cú pháp có thể tạo phụ thuộc sai.

Ngược lại, nếu ba nơi độc lập đều triển khai *cùng quy định thuế* và cùng phải đổi khi thuế suất thay đổi, đó là bằng chứng mạnh rằng một chính sách đang bị sao chép. Hãy trích xuất **khái niệm nghiệp vụ chung** và định nghĩa hợp đồng kết quả; tránh tạo một hàm tiện ích chỉ “khử số dòng trùng”.

### 2.3. Shotgun Surgery không chỉ là “nhiều file bị sửa”

Một lần đổi tên API công khai có thể hợp lý khi nhiều client phải cập nhật. Nhưng yêu cầu “đổi quy tắc tính phí giao hàng” mà lại buộc sửa controller, email, báo cáo và hóa đơn vì mỗi nơi tự tính phí thì gợi ý **phân tán quyền quyết định**. Đếm file là bước đầu; hãy tìm *vì sao từng file phải đổi*.

## 3. Ví dụ xuyên suốt: đừng sửa triệu chứng trước khi tìm trách nhiệm

Giả sử một ứng dụng bán hàng có đoạn TypeScript rút gọn sau. Các tên kiểu và repository chỉ để minh họa, chưa phải mã có thể chạy độc lập.

~~~typescript
class CheckoutController {
  constructor(private orders: OrderRepository) {}

  checkout(order: Order): Receipt {
    const subtotal = order.items.reduce(
      (sum, item) => sum + item.unitPrice * item.quantity, 0
    );

    let discount = 0;
    if (order.customer.level === "GOLD") {
      discount += subtotal * 0.1;
    }
    if (order.coupon?.active) {
      discount += Math.min(order.coupon.amount, subtotal * 0.2);
    }

    const shipping = order.address.country === "VN"
      ? 25_000
      : 150_000;

    const total = Math.max(0, subtotal - discount) + shipping;
    this.orders.save(order, total);
    return { total };
  }
}
~~~

### 3.1. Quan sát được gì, và chưa thể kết luận gì?

Có thể quan sát rằng controller đọc sâu dữ liệu đơn hàng, tự tính giảm giá và phí vận chuyển, rồi lưu kết quả. Đó là dấu hiệu của **Feature Envy** đối với dữ liệu miền, có thể dần thành **Long Method** nếu số nhánh quy tắc tăng. Tuy nhiên, ngay từ đoạn mã này ta **chưa** thể kết luận phải chuyển mọi phép tính vào đối tượng **Order**: có thể dự án đang cố ý dùng mô hình dữ liệu thuần và các dịch vụ chính sách riêng.

Những câu hỏi cần tìm lời giải:

1. Chính sách hạng khách hàng, coupon và vận chuyển do nhóm nào sở hữu? Mỗi chính sách thay đổi theo lịch nào?
2. Có nơi nào khác cũng tính giảm giá hoặc phí vận chuyển, chẳng hạn xuất hóa đơn hay ứng dụng di động?
3. **Order** là entity chứa hành vi, một record bất biến, hay DTO chuyển qua API? Trách nhiệm hợp lệ của nó là gì?
4. Việc lưu đơn có cần giao dịch/kiểm soát nhất quán với giá đã tính hay không?
5. Test hiện tại bao phủ coupon hết hiệu lực, tổng giảm giá vượt subtotal, đơn quốc tế, số tiền âm, làm tròn tiền tệ như thế nào?

Các câu trả lời này mới giúp quyết định ranh giới thiết kế. Thấy nhiều dấu chấm truy cập thuộc tính chưa đủ để kết luận **Move Method** là lựa chọn đúng.

### 3.2. Hai giả thuyết cạnh tranh

| Giả thuyết | Bằng chứng ủng hộ | Bằng chứng làm yếu giả thuyết |
| --- | --- | --- |
| **H1: Controller đang sở hữu sai chính sách giá và vận chuyển.** | Mỗi thay đổi chính sách đều sửa controller; nhiều API tính lặp; test nghiệp vụ phụ thuộc môi trường web. | Controller chỉ gọi các rule được cấu hình, không quyết định; thay đổi giá chỉ xảy ra ở một mô-đun chính sách. |
| **H2: Controller là nơi phối hợp hợp lý; khó khăn chủ yếu do cách viết thiếu rõ ràng.** | Quy tắc đơn giản, ổn định; không lặp; test dễ; phương thức điều phối theo thứ tự nghiệp vụ. | Bất kỳ thay đổi coupon nào cũng kéo theo thay đổi web, email, xuất dữ liệu; điều kiện ngày càng tăng. |

Nếu H1 được củng cố, ta có thể đưa việc tính giá vào dịch vụ chính sách; controller giữ trách nhiệm phối hợp. Ví dụ về **đích thiết kế có điều kiện**:

~~~typescript
class CheckoutController {
  constructor(
    private pricing: PricingPolicy,
    private shipping: ShippingPolicy,
    private orders: OrderRepository
  ) {}

  checkout(order: Order): Receipt {
    const subtotal = this.pricing.subtotal(order.items);
    const discount = this.pricing.discount(
      order.customer, order.coupon, subtotal
    );
    const shippingFee = this.shipping.quote(
      order.address, order.items
    );
    const total = Math.max(0, subtotal - discount) + shippingFee;

    this.orders.save(order, total);
    return { total };
  }
}
~~~

Trong ví dụ này, **PricingPolicy** và **ShippingPolicy** là các khái niệm có trách nhiệm rõ, được dùng lại khi thực sự có cùng quy tắc. Chúng không nhất thiết là hai interface và hàng loạt lớp triển khai: nếu ứng dụng nhỏ, một đối tượng hoặc hàm miền với tên rõ có thể đủ. Nếu dữ liệu và bất biến thuộc chính **Order**, đặt hành vi bên **Order** cũng có thể là thiết kế tốt hơn. Cần xác định cách hệ thống quản lý tính nhất quán, tiền tệ và phụ thuộc trước khi quyết định.

Phép tính trong ví dụ được giữ nguyên để minh họa **refactoring bảo toàn hành vi**; công thức coupon đúng hay sai theo nghiệp vụ là một vấn đề khác. Nếu thay đổi công thức, thứ tự áp dụng giảm giá hoặc làm tròn, đó là **thay đổi hành vi**, phải được phê chuẩn và kiểm thử riêng.

### 3.3. Tại sao “chỉ Extract Method” có thể chưa đủ?

Đổi **checkout** thành các lời gọi **calculateSubtotal()**, **calculateDiscount()**, **calculateShipping()** nằm trong cùng controller thường khiến hàm chính ngắn hơn. Nhưng nếu mọi thay đổi chính sách vẫn phải sửa controller và những client khác vẫn tính lặp, **nguyên nhân phân tán trách nhiệm vẫn còn**. Extract Method là bước giúp mã dễ đọc, không mặc nhiên giải quyết ranh giới sở hữu.

Ngược lại, tạo nhiều dịch vụ khi chỉ có một quy tắc ngắn, ổn định có thể khiến người đọc phải nhảy qua nhiều file. Mục tiêu là **giảm chi phí của loại thay đổi có thật**, không phải tối đa số lớp.

## 4. Thu thập bằng chứng để đi từ dấu hiệu đến chẩn đoán

Một cuộc điều tra nhỏ, có thể lặp lại, thường đáng tin cậy hơn việc “cảm thấy” mã khó đọc.

### Bước 1 — Mô tả triệu chứng bằng sự kiện quan sát được

Ghi tên hàm/lớp, vị trí, số dòng, nhóm nhánh, những phụ thuộc và tình huống gây khó. Ví dụ: “Trong ba yêu cầu đổi chính sách hoàn tiền gần đây, cả **RefundController**, **InvoiceService** và **EmailRenderer** đều cần sửa phép tính hoàn tiền”.

Tránh những nhãn chưa có bằng chứng như “lớp này vi phạm SRP” hoặc “đây chắc chắn là thiết kế tệ”. **Single Responsibility Principle** có thể dùng để đặt câu hỏi về *lý do thay đổi*, nhưng không thể chứng minh chỉ bằng số phương thức.

### Bước 2 — Chọn một kịch bản thay đổi cụ thể

Hỏi: “Nếu tuần tới có yêu cầu X, chính xác nơi nào cần sửa?”. Dùng một thay đổi nghiệp vụ nhỏ và thực tế, ví dụ tăng mức miễn phí giao hàng cho một vùng, thay quy tắc hoàn tiền, thêm hình thức coupon. Kịch bản rõ làm nổi bật ranh giới có liên quan; những nhận định chung như “class lớn khó bảo trì” thường quá mơ hồ.

### Bước 3 — Lập bản đồ trách nhiệm, dữ liệu và phụ thuộc

Đọc luồng gọi: ai nhận input, ai sở hữu dữ liệu, ai quyết định chính sách, ai thực hiện I/O, ai hiển thị kết quả. Tìm nơi quy tắc bị tính lại hoặc nơi dữ liệu bị chuyển qua nhiều tầng chỉ để một tầng xa quyết định. Kiểm tra khả năng tách từng nhóm logic mà không tạo chu kỳ phụ thuộc.

Với **Large Class**, thử nhóm phương thức theo dữ liệu chúng truy cập và theo lý do chúng thay đổi. Với **Feature Envy**, phân biệt **truy vấn dữ liệu để phối hợp** (có thể hợp lệ) và **tự thực thi quyết định vốn thuộc đối tượng khác** (đáng xem xét).

### Bước 4 — Tìm bằng chứng và phản chứng

| Nguồn | Cách dùng | Giới hạn cần nhớ |
| --- | --- | --- |
| **Git history / change history** | Xem những file thường phải đổi cùng nhau vì cùng một yêu cầu; đọc commit/PR để biết *lý do*. | File cùng đổi do formatting, rename hoặc release không chứng minh cùng trách nhiệm. |
| **Bug report và incident** | Tìm lỗi xuất phát từ việc cập nhật không đồng đều các bản sao quy tắc. | Một lỗi riêng lẻ chưa đại diện cho xu hướng. |
| **Test và coverage** | Xác định hành vi hiện tại, các ca biên, mức cô lập kiểm thử của chính sách. | Coverage cao không bảo đảm assertion đủ mạnh hay thiết kế tốt. |
| **Call graph / dependency graph** | Lần theo chiều phụ thuộc, dữ liệu được truyền và những điểm quyết định lặp lại. | Cấu trúc tĩnh không luôn phản ánh dependency injection hoặc gọi động. |
| **Metrics** | Dùng số dòng, độ phức tạp, coupling, cohesion, churn để ưu tiên khu vực cần điều tra. | Không có một ngưỡng áp dụng cho mọi ngôn ngữ, domain và kiến trúc. |
| **Trao đổi với người hiểu domain** | Xác minh hai đoạn giống nhau có cùng chính sách và cùng điều kiện thay đổi không. | Ý kiến cần đối chiếu với code, test và yêu cầu thực tế. |

Các chỉ số nên dùng đúng ý nghĩa:

- **LOC / method length:** kích thước bề mặt phải đọc; không đo trực tiếp số trách nhiệm.
- **Cyclomatic complexity:** số đường đi điều khiển độc lập, giúp hình dung số ca kiểm thử tối thiểu; không đo đầy đủ độ khó hiểu.
- **Cognitive complexity:** ước lượng khó khăn khi theo dõi cấu trúc rẽ nhánh/lồng nhau; phụ thuộc cách công cụ tính.
- **Coupling / fan-out:** số phụ thuộc mà một thành phần dùng; cao chưa chắc sai nếu đó là lớp điều phối có chủ đích.
- **Cohesion / nhóm thuộc tính được dùng chung:** gợi ý thành phần có bao nhiêu mối quan tâm; cần hiểu mô hình miền.
- **Change frequency và co-change:** nơi thay đổi thường xuyên và đồng thời; là bằng chứng quan trọng về chi phí bảo trì nếu được phân loại theo mục đích commit.

**Không tối ưu chỉ số một cách máy móc.** Một lần tách phương thức có thể giảm LOC của hàm gốc nhưng tăng số lượt chuyển file khi đọc; một lớp trung gian có thể giảm coupling cục bộ mà tăng độ phức tạp toàn hệ thống.

### Bước 5 — So sánh ít nhất một giải thích thay thế

Ví dụ, “phải sửa bốn file khi thêm thuộc tính mới” có thể do thiết kế phân tán; cũng có thể là vì bốn định dạng đầu ra hợp lệ đều cần trường mới. Tìm phản chứng: nếu loại bỏ các chỉnh sửa hiển thị/serialization, còn chỗ nào phải tính lại cùng một quyết định không? Chỉ khi đó mới cân nhắc gom quy tắc.

### Bước 6 — Ưu tiên theo rủi ro thay đổi

Xếp ưu tiên cao hơn cho nơi thay đổi thường xuyên, lỗi hay tái diễn, quy tắc dễ sai lệch hoặc test tốn công. Smell nằm trong một đoạn mã ổn định, được cô lập và dễ đọc có thể chỉ cần theo dõi. Chi phí refactoring, kiến trúc hiện tại và deadline là ngữ cảnh quyết định.

## 5. Chọn refactoring từ nguyên nhân đã được kiểm chứng

Đừng ánh xạ cứng “smell A → kỹ thuật B”. Chọn kỹ thuật xử lý **cơ chế gây rủi ro**, và cân nhắc bước nhỏ nhất có thể kiểm tra.

| Khi bằng chứng cho thấy… | Có thể cân nhắc… | Cảnh báo |
| --- | --- | --- |
| Một phương thức có các bước rõ, nhưng quá nhiều chi tiết che mục đích. | **Extract Method**, đặt tên theo ý nghĩa, giảm lồng điều kiện. | Không băm nhỏ thuật toán liền mạch chỉ để hạ LOC. |
| Hành vi dùng chủ yếu dữ liệu/bất biến của một đối tượng khác và thuộc trách nhiệm đối tượng đó. | **Move Method**, đưa quyết định gần chủ sở hữu dữ liệu hoặc dùng phương thức miền. | Không chuyển I/O hoặc orchestration vào entity chỉ vì thấy nhiều lần truy cập thuộc tính. |
| Lớp có những nhóm phương thức thay đổi độc lập, sử dụng ít trạng thái chung. | **Extract Class**, tách thành phần theo trách nhiệm. | Tránh tách thành những lớp phải liên tục gọi ngược nhau hoặc truy cập dữ liệu nội bộ. |
| Nhiều nơi thực hiện *cùng* chính sách nên thường sửa cùng nhau. | Gom logic chung vào **domain service / policy / value object** phù hợp, hoặc đưa API chung về nơi sở hữu. | Tránh “shared utility” có nhiều cờ chế độ và trở thành điểm phụ thuộc lớn. |
| Có các biến thể nghiệp vụ có ranh giới, thay đổi độc lập. | **Strategy**, polymorphism, bảng quy tắc hoặc các hàm riêng tùy độ phức tạp. | Không gộp các hành vi chỉ giống cú pháp nhưng khác ý nghĩa. |
| Danh sách tham số luôn truyền cùng nhau và mang một khái niệm nhất quán. | **Introduce Parameter Object** hoặc value object. | Không chỉ bọc dữ liệu để giấu một hợp đồng thiết kế chưa rõ. |
| Một thay đổi đụng nhiều tầng vì cùng một quyết định bị lặp ở từng tầng. | Xác lập nguồn tính toán duy nhất và truyền **kết quả** tới nơi tiêu thụ. | Vẫn tôn trọng transaction, phiên bản dữ liệu và yêu cầu hiệu năng; không tạo service chia sẻ tùy tiện. |

**Thứ tự thực dụng:** bảo vệ hành vi bằng test → làm rõ quan sát/ý định → thực hiện thay đổi cấu trúc nhỏ → chạy test → xem lại dependency và kịch bản thay đổi. Sau mỗi bước, hỏi: “Nếu yêu cầu tương tự xuất hiện, ta còn cần sửa bao nhiêu nơi *vì cùng một lý do*?”.

## 6. Xác minh refactoring đã giải quyết nguyên nhân

Refactoring về nguyên tắc giữ nguyên hành vi quan sát được. Nếu cần sửa nghiệp vụ, hãy tách việc sửa nghiệp vụ khỏi tái cấu trúc để có thể xác định chính xác nguyên nhân khi test thất bại.

### Trước khi sửa

- Ghi lại hành vi hiện có bằng unit test, integration test hoặc **characterization test** nếu code cũ thiếu đặc tả. Test với input điển hình, null/empty, ranh giới điều kiện, lỗi, rounding, timezone hoặc concurrency khi liên quan.
- Chọn kịch bản thay đổi làm thước đo: chẳng hạn “thêm quy tắc coupon mới cần sửa chỗ nào, phải mock bao nhiêu dependency, cần kiểm tra bao nhiêu bản sao tính giá?”.
- Ghi metric ban đầu như complexity, số phụ thuộc hoặc những nơi đang trùng chính sách. Metric chỉ hỗ trợ đánh giá cùng ngữ cảnh.

### Trong khi sửa

- Thực hiện bước nhỏ, giữ test xanh; chỉ đổi tên/di chuyển/tách logic khi đã hiểu tác động.
- Tránh vô tình thay thứ tự các phép tính có tác động (nhất là tiền tệ), thời điểm I/O, exception, giao dịch hay public API.
- Để lời gọi điều phối nói rõ *ý định*; chính sách đặt ở thành phần có trách nhiệm và dễ test.

### Sau khi sửa

Đánh giá trên **cùng kịch bản thay đổi**. Nếu quy tắc coupon mới chỉ cần sửa một nơi có test độc lập, còn controller chỉ gọi hợp đồng ổn định, đó là tín hiệu tốt về tính cục bộ của thay đổi. Nếu số dòng giảm nhưng mỗi thay đổi vẫn sửa đồng loạt bốn nơi, dấu hiệu bề ngoài đã thay đổi nhưng vấn đề thiết kế còn tồn tại.

Hỏi thêm: độ rõ ràng có tăng không; dependency có hướng hợp lý không; test chạy tin cậy không; có tạo vòng phụ thuộc, lớp trống rỗng hay nhiều bước gián tiếp không? **Kết quả refactoring là khả năng thay đổi có kiểm soát**, không phải một con số đẹp duy nhất.

## 7. Tình huống đối chiếu: cùng triệu chứng, quyết định khác nhau

### Tình huống A — Hai đoạn tính phí trùng nhau

**Quan sát:** Hệ thống báo giá và hệ thống lập hóa đơn có cùng công thức tính phí. **Giả thuyết 1:** đây là một chính sách sao chép, nên hợp nhất. **Giả thuyết 2:** báo giá là ước tính, hóa đơn dùng tỷ giá và làm tròn tại thời điểm chốt, nên hai quy tắc có vòng đời khác nhau.

**Kiểm chứng:** đọc yêu cầu nghiệp vụ, test rounding và lịch sử commit. Nếu cả hai có cùng contract và luôn thay đổi cùng nhau, cân nhắc dùng một chính sách. Nếu có quy tắc khác nhau, giữ ranh giới; có thể chỉ chia sẻ phép toán thuần túy không mang chính sách. Tên hàm giống nhau không phải bằng chứng đủ.

### Tình huống B — Large Class trong hệ thống nhập dữ liệu

**Quan sát:** Lớp **ImportJob** có hàng chục phương thức. **Giả thuyết 1:** đang trộn validate, chuyển đổi, lưu trữ và báo cáo, nên cần tách. **Giả thuyết 2:** đây là một pipeline có trạng thái chung và một lý do thay đổi thống nhất, nên việc tách tùy tiện tăng việc truyền trạng thái.

**Kiểm chứng:** đánh dấu method nào dùng trạng thái nào, lần theo lịch sử sửa đổi và thử viết test riêng cho validation. Nếu validation thay đổi độc lập và ít cần trạng thái của job, **Extract Class** có cơ sở. Nếu các bước chỉ là một thuật toán có quan hệ chặt, có thể ưu tiên cải thiện tên và chia nhỏ các đoạn nội bộ thay vì chia nhiều service.

### Tình huống C — Feature Envy hay phối hợp hợp lệ?

**Quan sát:** **PaymentCoordinator** gọi **Order**, **Inventory** và **PaymentGateway** trong một phương thức. Chỉ nhìn số lần gọi đối tượng khác dễ gắn nhãn Feature Envy. Nhưng coordinator có thể đang làm đúng công việc phối hợp một use case. Nếu nó còn tự áp quy tắc tồn kho, tính thuế và quyết định hạn mức của từng miền, đó mới là dấu hiệu cần chuyển **quyết định** về chủ sở hữu. Phân biệt **điều phối hành động** với **sở hữu chính sách** là trọng tâm.

### Tình huống D — Shotgun Surgery khi thêm phí mới

**Quan sát:** Đổi chính sách phí khiến **Checkout**, **Invoice**, **Email** và **Export** đều sửa. Nếu các nơi đều tự tính, thiết kế có thể thiếu một nơi quyết định phí. Khi đó nên tính một lần trong ranh giới giao dịch thích hợp rồi truyền kết quả (cùng version/tiền tệ nếu cần). Nếu mỗi nơi chỉ đổi cách *hiển thị* một loại phí mới, việc sửa nhiều nơi có thể là hệ quả hợp lệ của yêu cầu nhiều kênh. Cùng một số file thay đổi, nhưng nguyên nhân khác nhau.

## 8. Mẫu ghi nhận điều tra code smell

Mẫu ngắn dưới đây giúp việc review tập trung vào bằng chứng thay vì tranh luận theo cảm nhận:

| Mục | Ví dụ ghi nhận |
| --- | --- |
| **Triệu chứng** | Ba nơi tính lại phí vận chuyển, với điều kiện gần giống nhau. |
| **Tác động thực tế** | Lần thay đổi trước bỏ sót email xác nhận, làm khách hàng thấy phí không nhất quán. |
| **Kịch bản thay đổi** | Thêm miễn phí giao hàng cho đơn nội địa từ một ngưỡng mới. |
| **Giả thuyết chính** | Quyền quyết định phí đang phân tán; thiếu một contract về shipping quote. |
| **Giả thuyết thay thế** | Các kênh cố ý áp quy tắc khác nhau cho báo giá và phí cuối cùng. |
| **Bằng chứng/ phản chứng** | PR liên quan, test của từng kênh, ý kiến chủ sở hữu nghiệp vụ, đường gọi tính phí. |
| **Phương án** | Gom chính sách nếu cùng ngữ nghĩa; giữ biến thể tách biệt nếu contract khác nhau. |
| **Điều kiện thành công** | Một đổi chính sách đúng phạm vi chỉ sửa một nơi quyết định; kết quả ở các kênh nhất quán; test và hành vi cũ được bảo toàn. |

Mẫu này cũng dùng được khi review Long Method, Large Class và Feature Envy: hãy thay “phí” bằng một thay đổi cụ thể, rồi truy ra thành phần **thực sự có trách nhiệm** với quyết định đó.

## 9. Bài tập tự kiểm tra

**Bài 1.** Một tool báo hàm parse một định dạng file có complexity cao. Hàm có test đủ ca hợp lệ/sai định dạng, ít thay đổi và không làm việc I/O. Bạn có nên lập tức chia thành 20 hàm không?

**Gợi ý:** Chưa. Cần xem độ rõ của máy trạng thái, nhóm bước có tên ý nghĩa hay không, và liệu việc chia nhỏ có giúp đọc/test hơn. Chỉ số là tín hiệu ưu tiên xem xét, không phải lý do đủ để refactor.

**Bài 2.** Một yêu cầu đổi điều kiện ưu đãi khiến ba service phải chỉnh cùng phép so sánh hạng khách. Test trong ba service dùng dữ liệu đầu vào giống nhau. Bạn cần tìm gì trước khi trích xuất?

**Gợi ý:** Xác minh chúng áp cùng một chính sách và cùng vòng đời hay không; đọc thay đổi trước đó, kiểm tra khác biệt về ngoại lệ, điểm áp dụng và version. Nếu là một quyết định nghiệp vụ chung, chọn nơi sở hữu policy rồi dùng một contract được test; nếu không, đừng ép hợp nhất.

**Bài 3.** Sau khi tách một lớp lớn thành năm lớp, LOC của từng lớp giảm một nửa nhưng thêm tính năng mới cần sửa cả năm. Refactoring đã thành công chưa?

**Gợi ý:** Chưa đủ cơ sở để xem là thành công. Kiểm tra năm lớp có đang chia sẻ một quyết định vốn nên tập trung, có phụ thuộc vòng hay không, và so sánh kịch bản thay đổi trước/sau. Độ ngắn của lớp không thay cho trách nhiệm rõ ràng.

## Ghi nhớ

- **Triệu chứng** là điều nhìn thấy trong code; **nguyên nhân** là cơ chế phân bổ trách nhiệm hoặc phụ thuộc giải thích vì sao việc thay đổi trở nên khó.
- **Tác động và bối cảnh** quyết định mức ưu tiên; lịch sử thay đổi, test, data flow và metrics giúp kiểm chứng, nhưng không có một chỉ số đơn lẻ nào kết luận thay ta.
- **Refactoring phù hợp** phải đi theo nguyên nhân được hỗ trợ bằng bằng chứng, giữ hành vi hiện tại và làm cho những thay đổi thực tế dễ thực hiện hơn.

Khi gặp một smell, câu hỏi giá trị nhất thường không phải “Tôi dùng kỹ thuật refactoring nào ngay bây giờ?” mà là: **“Thành phần nào đang phải thay đổi vì một quyết định mà nó không nên sở hữu, và bằng chứng nào cho thấy điều đó?”**
