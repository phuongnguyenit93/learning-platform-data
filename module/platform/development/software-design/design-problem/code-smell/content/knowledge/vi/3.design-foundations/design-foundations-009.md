# Đánh giá một trừu tượng qua mục đích, phạm vi và chi phí sử dụng

Khi gặp **Duplicate Code**, **Long Method** hoặc **Large Class**, phản xạ thường thấy là tạo một hàm chung, interface, base class hay một hệ thống quy tắc có thể cấu hình. Những kỹ thuật đó có thể cải thiện thiết kế, nhưng bản thân việc thêm trừu tượng không đảm bảo mã dễ hiểu và dễ bảo trì hơn. Một trừu tượng tốt phải giúp người phát triển làm việc với **khái niệm phù hợp**, che bớt chi tiết không cần biết và thay đổi được phần đúng trách nhiệm với chi phí hợp lý.

Bài học thuộc chương **Nền tảng thiết kế** trong module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module hướng tới việc nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, sau đó **đối chiếu ngữ cảnh, test và chỉ số** để chọn refactoring thay vì sửa theo cảnh báo một cách máy móc. Ở đây, ta luyện cách đánh giá một trừu tượng theo ba câu hỏi:

1. **Mục đích:** Trừu tượng đại diện cho khái niệm hay trách nhiệm nào; nó giúp giải quyết khó khăn thực tế gì?
2. **Phạm vi:** Ai cần dùng, ai sở hữu, chi tiết nào phải che giấu và biến thể nào thực sự nằm trong cùng hợp đồng?
3. **Chi phí sử dụng:** Người gọi, người đọc, người kiểm thử và người sửa đổi phải trả thêm những chi phí gì để dùng nó?

## 1. Trừu tượng là gì trong thiết kế phần mềm?

**Abstraction** là cách mô tả một khả năng, khái niệm hoặc quy tắc bằng những đặc điểm quan trọng đối với người dùng, đồng thời không bắt người dùng phụ thuộc vào mọi chi tiết triển khai. Nó có thể là:

- Một **hàm** diễn đạt quy tắc nghiệp vụ: tính tổng thanh toán từ đơn hàng.
- Một **kiểu dữ liệu** diễn đạt bất biến: số tiền dùng đơn vị nhỏ nhất của tiền tệ.
- Một **module** tập trung hành vi có cùng lý do thay đổi: chính sách giá của đơn hàng.
- Một **interface** diễn đạt khả năng mà nhiều triển khai có thể đáp ứng: cổng gửi thông báo.
- Một **adapter** bảo vệ ứng dụng khỏi chi tiết SDK hoặc giao thức bên ngoài.

Không phải trừu tượng nào cũng cần interface, kế thừa hoặc pattern nổi tiếng. Một hàm thuần (*pure function*) có tên tốt và đầu vào/đầu ra rõ ràng đã là một trừu tượng hữu ích. Ngược lại, hệ thống gồm factory, registry, generic handler và nhiều tầng ủy quyền có thể chỉ đổi chỗ chứa độ phức tạp.

Một phân biệt quan trọng:

| Khái niệm | Mô tả | Câu hỏi kiểm tra |
| --- | --- | --- |
| **Trừu tượng hóa** | Xác định hợp đồng hoặc ý nghĩa cần cho người dùng, ẩn chi tiết không liên quan | Người gọi có thể diễn đạt việc muốn làm mà không biết cách thực hiện không? |
| **Đóng gói** (*encapsulation*) | Giữ dữ liệu/trạng thái/chi tiết thực hiện trong một ranh giới kiểm soát | Thay đổi chi tiết bên trong có buộc người gọi sửa theo không? |
| **Tái sử dụng** | Nhiều nơi dùng chung mã hoặc khả năng | Các nơi đó có thực sự chung quy tắc, hay chỉ giống cú pháp? |
| **Tổng quát hóa** (*generalization*) | Tạo hợp đồng bao phủ nhiều trường hợp/biến thể | Các biến thể có chung bất biến và lý do thay đổi đủ ổn định không? |

Một thiết kế có thể tái sử dụng nhiều nhưng trừu tượng kém: mọi nghiệp vụ được ép qua một hàm nhận đối tượng cấu hình bất kỳ. Một thiết kế khác dùng rất ít kế thừa nhưng trừu tượng tốt: các thao tác nghiệp vụ có tên rõ, dữ liệu được kiểm soát và phụ thuộc đi qua ranh giới hợp lý.

## 2. Trục thứ nhất: đánh giá **mục đích**

Trước khi tạo hoặc sửa một trừu tượng, hãy phát biểu mục đích bằng một câu có thể kiểm chứng:

> "Trừu tượng này chịu trách nhiệm về **X**, nhằm để khi **Y** thay đổi, người phát triển chỉ cần hiểu/sửa **Z** mà vẫn giữ **hợp đồng H**."

Ví dụ:

> "Module tính giá chịu trách nhiệm về quy tắc giảm giá hiện hành; khi tỷ lệ VIP đổi, checkout và màn hình báo giá dùng cùng kết quả, không cần tự sao chép phép tính."

Câu này nói rõ **quy tắc**, **lý do thay đổi** và **người dùng**. Ngược lại, mục tiêu "tạo BaseManager để code sạch hơn" chưa nói rõ điều gì được cải thiện.

### 2.1. Một lý do thay đổi có thật

Một dấu hiệu trừu tượng có mục đích tốt là các hành vi được gom vào đó có **cùng lý do thay đổi**. Nếu nhóm thay quy tắc giảm giá, toàn bộ nơi sử dụng quy tắc cần nhận kết quả nhất quán. Khi ấy, đặt phép tính tại một điểm sở hữu rõ ràng có thể giảm rủi ro **Shotgun Surgery** và **Duplicate Code**.

Nhưng không phải cứ hai đoạn mã trông giống nhau là có chung lý do thay đổi:

- Hàm định giá giao dịch mới và hàm đọc hóa đơn lịch sử có thể cùng dùng giảm giá 10% hôm nay, nhưng hóa đơn lịch sử phải giữ chính sách đã áp dụng tại thời điểm mua.
- API v1 và v2 có thể có nhiều trường giống nhau, nhưng vẫn cần thay đổi độc lập để đảm bảo tương thích.
- Hai báo cáo cùng định dạng ngày tháng nhưng phục vụ các quốc gia hoặc hợp đồng khác nhau có thể phải phát triển khác nhau.

Gộp những hành vi có **nhịp thay đổi khác nhau** chỉ để xóa trùng lặp có thể khiến lần sửa sau phải thêm nhánh điều kiện, cờ chế độ và kiểm tra ngoại lệ. Khi đó, trừu tượng tạo thêm kết dính giữa các phần đáng ra độc lập.

### 2.2. Tên gọi và hợp đồng thể hiện đúng khái niệm

Tên nên giúp người đọc dự đoán **ngữ nghĩa**, thay vì chỉ mô tả cách triển khai. Ví dụ:

| Tên mơ hồ | Tên có thể tốt hơn nếu đúng với nghiệp vụ | Lý do |
| --- | --- | --- |
| **DataHelper** | **OrderPriceCalculator** | Làm rõ loại dữ liệu và quy tắc đang sở hữu |
| **processItem** | **calculateShippingFee** | Người gọi hiểu kết quả mong đợi |
| **GenericManager** | **InvoiceRepository** hoặc **InvoiceService** tùy trách nhiệm | Giới hạn khái niệm; tránh một nơi quản lý mọi thứ |
| **executeRule(type, flags, data)** | **calculatePayableCents(order)** nếu chỉ có một quy tắc tính tiền | Loại bỏ kiến thức về mã loại và cờ khỏi người gọi |

Tên tốt **không thay thế hợp đồng**. Cần làm rõ tiền điều kiện, hậu điều kiện, đơn vị đo, lỗi có thể xảy ra, tác dụng phụ và những trường hợp không được hỗ trợ. Một hàm "calculate..." âm thầm ghi database sẽ khiến người dùng bất ngờ, dù tên rất đẹp.

### 2.3. Kiểm tra khả năng thay thế chi tiết triển khai

Hãy thử hình dung thay thuật toán hoặc nhà cung cấp bên trong trừu tượng. Nếu mọi nơi gọi vẫn phải đổi theo vì biết quá nhiều về kiểu dữ liệu hay trình tự nội bộ, có thể trừu tượng đang **rò rỉ chi tiết** (*leaky abstraction*).

Không cần cố ẩn mọi thứ. Một API tính giá có thể hợp lý khi lộ khái niệm "đơn vị cent" và "tỷ lệ giảm giá" vì đó là một phần hợp đồng nghiệp vụ. Những gì cần ẩn là chi tiết không ổn định và không liên quan đối với người gọi.

## 3. Trục thứ hai: đánh giá **phạm vi**

Phạm vi trả lời: trừu tượng này phục vụ ai, sống ở tầng nào và ai có quyền thay đổi nó? **Chia sẻ càng rộng, chi phí phối hợp và giữ tương thích thường càng lớn.**

### 3.1. Chọn phạm vi hẹp nhất đủ cho trách nhiệm

| Phạm vi | Thường phù hợp khi | Chi phí và giới hạn |
| --- | --- | --- |
| **Hàm nội bộ trong một file** | Loại bỏ bước phức tạp của một hàm; chỉ một luồng cần hiểu | Ít phụ thuộc mới, dễ đổi; không dành cho nhiều consumer |
| **Hàm hoặc module trong một tính năng** | Nhiều hàm cùng dùng một bất biến hoặc quy tắc của tính năng | Cần xác định contract và test cho các consumer trong tính năng |
| **Thành phần dùng giữa nhiều tính năng** | Quy tắc có **cùng nghĩa**, chủ sở hữu và nhịp thay đổi giữa các tính năng | Thay đổi API có phạm vi ảnh hưởng lớn; nguy cơ "thư viện tiện ích" phình to |
| **Thư viện công khai / API dùng giữa các đội** | Hợp đồng đủ ổn định, có consumer thực tế và cơ chế phiên bản | Chi phí tài liệu, migration, tương thích, hỗ trợ và phát hành tăng đáng kể |
| **Ranh giới dịch vụ** | Có nhu cầu triển khai/khả năng mở rộng/quyền sở hữu độc lập rõ ràng | Thêm mạng, lỗi phân tán, quan sát vận hành và phối hợp giao thức |

Tách thành một service riêng **không tự động làm abstraction tốt hơn**. Với một phép tính thuần dùng trong cùng codebase, một module thường là ranh giới dễ dùng và dễ test hơn một dịch vụ gọi qua mạng.

### 3.2. Xác định ai sở hữu dữ liệu, hành vi và các bất biến

Trừu tượng nên đặt gần thành phần **có đủ thông tin và trách nhiệm** để thực thi hợp đồng. Ví dụ, nếu một phương thức liên tục đọc cấu trúc nội bộ của đối tượng khác để quyết định trạng thái của đối tượng đó, đây có thể là **Feature Envy**. Kỹ thuật **Move Method** đôi khi hợp lý vì chuyển hành vi về nơi sở hữu dữ liệu và bất biến.

Tuy nhiên, không phải truy cập dữ liệu của đối tượng khác luôn sai. Một **adapter** chuyên chuyển DTO từ hệ thống ngoài vào mô hình nội bộ có lý do chính đáng để đọc nhiều trường từ DTO; đưa logic ấy vào DTO sinh tự động có thể làm sai ranh giới sở hữu. Phải xét nghĩa vụ thiết kế và vòng đời của từng thành phần.

### 3.3. Đặt giới hạn rõ cho abstraction

Trước khi công bố một interface, hãy xác nhận:

1. **Ai là consumer?** Có ít nhất những nhu cầu cụ thể nào, hay chỉ là dự đoán "sau này sẽ cần"?
2. **Điều gì ổn định?** Dữ liệu đầu vào, đầu ra, lỗi và các bất biến có cùng nghĩa giữa các consumer không?
3. **Điều gì được phép khác?** Thuật toán, nguồn dữ liệu, giao thức hay chiến lược thật sự thay đổi độc lập ở đâu?
4. **Điều gì cố ý nằm ngoài?** Ví dụ, module giá hiện hành không chịu trách nhiệm tự tái tính hóa đơn lịch sử.
5. **Thay đổi lan tới đâu?** Sửa một implementation có buộc sửa tất cả consumer, file cấu hình, test hay bước triển khai không?

Một trừu tượng đủ hẹp vẫn có thể phát triển khi xuất hiện nhu cầu thật. Thiết kế một API quá rộng ngay từ đầu thường làm mọi thay đổi khó khăn hơn vì phải duy trì cả những khả năng không ai dùng.

## 4. Trục thứ ba: đánh giá **chi phí sử dụng**

Chi phí không chỉ là số dòng code. Người phát triển phải trả công khi **tìm**, **hiểu**, **gọi**, **kiểm thử**, **sửa** và **duy trì** trừu tượng đó. Một lớp trung gian có thể giảm 20 dòng lặp nhưng buộc người đọc đi qua năm file để hiểu kết quả.

| Nhóm chi phí | Câu hỏi cần hỏi | Ví dụ tín hiệu |
| --- | --- | --- |
| **Chi phí nhận thức** | Người đọc phải biết bao nhiêu khái niệm mới? Có thể lần theo luồng xử lý không? | Factory, registry, strategy, callback chồng nhau chỉ để gọi một phép tính |
| **Chi phí dùng API** | Người gọi có cần truyền flag, cấu hình, type token, đối tượng giả hay tự gọi đúng trình tự không? | Một hàm có nhiều tham số boolean hoặc cấu hình chỉ dùng một trường hợp |
| **Chi phí phụ thuộc** | Phần nào phải biết kiểu và chi tiết của phần nào? Có phát sinh vòng phụ thuộc không? | Module miền nghiệp vụ import framework UI hoặc SDK bên ngoài |
| **Chi phí thay đổi** | Một thay đổi quy tắc kéo theo bao nhiêu nơi phải chỉnh? | Sửa interface làm vỡ nhiều caller không liên quan |
| **Chi phí kiểm thử** | Có thể dựng dữ liệu và xác minh kết quả trực tiếp không? | Phải khởi động container, mạng và nhiều mock cho một phép tính thuần |
| **Chi phí vận hành** | Abstraction có thêm cấp phát, chuyển đổi dữ liệu, I/O hay hop mạng không? | Đưa xử lý nội bộ qua RPC dù không cần triển khai độc lập |
| **Chi phí duy trì hợp đồng** | Ai chịu trách nhiệm tài liệu, phiên bản, migration và hỗ trợ consumer? | Thư viện chia sẻ không thể đổi chữ ký vì quá nhiều nhóm phụ thuộc |

Chi phí có thể được **trả một lần** (thiết kế, chuyển đổi, test ban đầu) hoặc **lặp lại** (thêm option mỗi khi nghiệp vụ đổi, đi qua nhiều tầng khi debug). Lợi ích cũng có thể là giảm lỗi lệch quy tắc, tăng khả năng test và cô lập thay đổi. Do đó, nên so sánh **tổng chi phí dự kiến trong bối cảnh sử dụng**, không chỉ thời gian viết lần đầu.

### 4.1. Dấu hiệu trừu tượng đang quá đắt

- Một thay đổi đơn giản đòi hỏi sửa nhiều lớp adapter, interface, factory và registry.
- Người gọi cần đọc implementation để biết có thể gọi API như thế nào.
- Hầu hết tham số cấu hình chỉ có đúng một giá trị và chưa có biến thể thực tế.
- **Base class** bắt lớp con cung cấp phương thức không có ý nghĩa với chúng.
- Các biến thể được phân biệt bởi nhiều cờ boolean, chuỗi tên loại hoặc phép ép kiểu.
- Hành vi và tác dụng phụ bị che đến mức việc debug khó hơn.
- Interface có một implementation duy nhất và không giúp phân định một ranh giới phụ thuộc hoặc kiểm thử cụ thể.

Một interface có một implementation **không nhất thiết là sai**: nó có thể có ý nghĩa nếu tạo một ranh giới kiến trúc, thay thế phụ thuộc I/O hoặc hỗ trợ kiểm thử hợp lý. Vấn đề là **giá trị thực** của interface so với chi phí thêm tầng gián tiếp.

### 4.2. Ước lượng lợi ích mà không biến thành phép tính giả chính xác

Giả sử nhóm có hai nơi cùng duy trì một quy tắc, và trong các đợt thay đổi gần đây mỗi lần phải kiểm tra/chỉnh cả hai. Một hàm dùng chung có thể giảm chi phí đồng bộ và rủi ro sửa thiếu. Nhưng nếu phải tạo cả một engine cấu hình với nhiều cơ chế extension để đáp ứng đúng hai nơi ấy, chi phí hiểu và kiểm thử có thể lớn hơn lợi ích.

Có thể đặt câu hỏi định tính: **Trong ba đến năm thay đổi dự kiến tiếp theo, phương án nào giúp sửa đúng nhanh và an toàn hơn?** Nếu có dữ liệu PR, thời gian review, lỗi hồi quy hay số file thường sửa cùng, dùng những bằng chứng đó. Không nên gán điểm số tùy ý rồi coi tổng điểm là kết luận khách quan.

## 5. Ví dụ xuyên suốt: trừu tượng quy tắc giảm giá

Giả sử checkout và màn hình báo giá trong cùng một ứng dụng cần tính số tiền phải trả theo **chính sách hiện hành**: khách VIP được giảm 10%; khách thường không giảm. Tiền biểu diễn bằng **đơn vị nhỏ nhất** (cents), quy tắc làm tròn là làm tròn tới cent gần nhất. Trong ví dụ, đầu vào đã được validate tại biên hệ thống và nằm trong dải số an toàn.

### 5.1. Ban đầu: hai nơi tự sao chép quy tắc

~~~ts
type Tier = "regular" | "vip";
type Order = { subtotalCents: number; tier: Tier };

function checkoutPayableCents(order: Order): number {
  const discountBps = order.tier === "vip" ? 1000 : 0;
  return Math.round(
    order.subtotalCents * (10_000 - discountBps) / 10_000
  );
}

function previewPayableCents(order: Order): number {
  const discountBps = order.tier === "vip" ? 1000 : 0;
  return Math.round(
    order.subtotalCents * (10_000 - discountBps) / 10_000
  );
}
~~~

Hai hàm chỉ khác tên và đều làm cùng phép tính. Khi chính sách VIP thay đổi, nhóm phải sửa hai nơi. Điều đó gợi ý **Duplicate Code** và nguy cơ **Shotgun Surgery**. Nhưng trước khi gộp phải xác nhận checkout và preview có cùng quy tắc, cùng thời điểm áp dụng chính sách, cùng cách làm tròn, cùng loại tiền và cùng cách xử lý biên.

### 5.2. Cách trừu tượng quá sớm: một "rule engine" tổng quát

Ví dụ sau minh họa **thiết kế cần nghi vấn**, không phải cách triển khai nên áp dụng:

~~~ts
type RuleContext = Record<string, unknown>;

interface GenericRule {
  ruleName: string;
  execute(
    context: RuleContext,
    options: Record<string, unknown>
  ): unknown;
}

class PricingRuleRegistry {
  private rules = new Map<string, GenericRule>();

  register(rule: GenericRule): void {
    this.rules.set(rule.ruleName, rule);
  }

  execute(name: string, context: RuleContext): unknown {
    const rule = this.rules.get(name);
    if (!rule) throw new Error("Unknown rule");
    return rule.execute(context, {});
  }
}
~~~

Mục đích "dùng chung phép tính giảm giá" đã biến thành một hệ thống hỗ trợ đăng ký mọi loại quy tắc. Các rủi ro thiết kế gồm: mất kiểu dữ liệu ở ranh giới, kết quả là **unknown** cần ép kiểu, lỗi chỉ xuất hiện lúc chạy nếu thiếu đăng ký, nhiều tầng phải tìm khi debug và phải test cơ chế registry bên cạnh phép tính. Nếu chưa có nhu cầu cấu hình động, plugin hay nhiều chiến lược độc lập, hệ thống này có phạm vi và chi phí quá lớn so với bài toán.

Không thể kết luận registry luôn là anti-pattern. Nó có thể hợp lý trong một sản phẩm thật sự hỗ trợ plugin độc lập hoặc quy tắc do người dùng cấu hình. Kết luận phải dựa trên nhu cầu hiện hữu, hợp đồng và bằng chứng sử dụng.

### 5.3. Cách trừu tượng vừa đủ: một phép tính có trách nhiệm rõ

Khi đã xác nhận hai luồng thực sự dùng **cùng quy tắc hiện hành**, có thể thực hiện **Extract Function** và đặt phép tính gần miền nghiệp vụ giá:

~~~ts
type Tier = "regular" | "vip";
type Order = { subtotalCents: number; tier: Tier };

// Một nguồn chân lý cho chính sách giá đang áp dụng.
function calculatePayableCents(order: Order): number {
  const discountBps = order.tier === "vip" ? 1000 : 0;
  return Math.round(
    order.subtotalCents * (10_000 - discountBps) / 10_000
  );
}

export function checkoutPayableCents(order: Order): number {
  return calculatePayableCents(order);
}

export function previewPayableCents(order: Order): number {
  return calculatePayableCents(order);
}
~~~

Đây là trừu tượng nhỏ, không cần base class hay registry. Cả hai API riêng cho từng luồng được giữ nếu cần; hành vi thực được tập trung ở một vị trí. Xét ba trục:

| Trục | Đánh giá phương án hàm tính giá |
| --- | --- |
| **Mục đích** | Đại diện cho quy tắc tính số tiền phải trả hiện hành; giảm nguy cơ checkout và preview lệch nhau |
| **Phạm vi** | Nội bộ tính năng đặt giá; hai caller có cùng semantics, không mặc nhiên xuất ra thư viện toàn công ty |
| **Chi phí** | Thêm một bước gọi hàm nhưng giảm mã lặp; dễ test; thay đổi chính sách hiện hành tại một nơi |

Hàm này chưa nhất thiết phải là interface. Chỉ cân nhắc **Strategy** hoặc một tập implementation được chọn rõ ràng khi xuất hiện biến thể thật sự: ví dụ chính sách giá theo thị trường khác nhau, được xác nhận là cần thay thế độc lập và có hợp đồng ổn định.

### 5.4. Kiểm chứng bằng test và hành vi quan sát được

Ví dụ với Vitest, giả sử hai hàm được export từ file **pricing.ts**:

~~~ts
import { describe, expect, it } from "vitest";
import {
  checkoutPayableCents,
  previewPayableCents,
} from "./pricing";

describe("chinh sach giam gia hien hanh", () => {
  it("tinh giong nhau o checkout va preview", () => {
    const vip = { subtotalCents: 10_000, tier: "vip" } as const;
    const regular = {
      subtotalCents: 10_000,
      tier: "regular",
    } as const;

    expect(checkoutPayableCents(vip)).toBe(9_000);
    expect(previewPayableCents(vip)).toBe(9_000);
    expect(checkoutPayableCents(regular)).toBe(10_000);
    expect(previewPayableCents(regular)).toBe(10_000);
  });

  it("giu quy tac lam tron voi so tien le", () => {
    const vip = { subtotalCents: 105, tier: "vip" } as const;
    expect(checkoutPayableCents(vip)).toBe(95);
    expect(previewPayableCents(vip)).toBe(95);
  });
});
~~~

Test thể hiện **hợp đồng nghiệp vụ**, không kiểm tra chi tiết rằng hai API gọi đúng tên hàm nội bộ. Cần bổ sung trường hợp ranh giới dữ liệu và kiểm thử tích hợp thanh toán tương ứng với ứng dụng thật. Khi refactoring, cố gắng giữ nguyên kết quả đầu ra và tác dụng phụ; **đổi tỷ lệ VIP từ 10% sang 15% là thay đổi nghiệp vụ riêng**, cần test kỳ vọng mới.

Một lời cảnh báo về phạm vi: nếu sau này tạo chức năng xem **hóa đơn đã phát hành**, không nên tự động tái sử dụng phép tính theo chính sách hiện hành để dựng lại tiền phải trả của giao dịch cũ. Hóa đơn lịch sử có thể cần **số tiền và phiên bản chính sách đã chốt khi giao dịch**. Sự giống nhau ở phép tính không làm hai trách nhiệm trở thành một.

## 6. Phân biệt trừu tượng hữu ích và trừu tượng sai

### 6.1. Sự trùng lặp có khi rẻ hơn sự kết dính sai

Giả sử có hai quy tắc:

- **Phí giao hàng đi:** miễn phí nếu đơn đặt hàng vượt một ngưỡng.
- **Phí xử lý trả hàng:** cũng miễn phí nếu giá trị trả hàng vượt đúng ngưỡng ấy vào thời điểm hiện tại.

Nghe có vẻ nên tạo một hàm chung **calculateFee(amount, mode, isReturn, policyVersion)**. Nhưng hai chính sách do hai nhóm khác nhau quản lý và có thể thay đổi độc lập. Một hàm duy nhất sẽ liên tục nhận thêm flag và nhánh, kéo theo test chung phức tạp.

Cách hợp lý có thể là **giữ hai hàm nghiệp vụ riêng**, chỉ chia sẻ một phép tính thuần thực sự bất biến (nếu có) như làm tròn hay kiểm tra số tiền. Việc giữ một ít mã giống nhau có thể giúp hai miền phát triển độc lập. Nguyên tắc này thường được diễn đạt là **tránh trừu tượng sai quan trọng hơn xóa mọi sự lặp lại**.

### 6.2. Hợp đồng chung phải rõ hơn từng implementation

Một interface có giá trị khi consumer chỉ cần biết **hành vi ổn định**, còn chi tiết phía sau có thể thay thế:

~~~ts
// Miền nghiệp vụ cần gửi sự kiện, không cần biết SDK.
interface OrderEventPublisher {
  publishPaid(orderId: string): Promise<void>;
}

async function markOrderPaid(
  orderId: string,
  publisher: OrderEventPublisher
): Promise<void> {
  // Trong hệ thống thật, cập nhật trạng thái và phát sự kiện
  // phải có cơ chế bảo đảm nhất quán phù hợp, ví dụ outbox.
  await publisher.publishPaid(orderId);
}
~~~

Interface này thể hiện phụ thuộc vào **khả năng công bố sự kiện**; implementation có thể dùng broker, SDK hoặc fake trong test. Mục đích và ranh giới tương đối rõ, nhưng đoạn ví dụ **không triển khai** transaction hay outbox thực tế. Không nên coi chỉ một lần gọi publish là bảo đảm tính nhất quán giữa database và broker.

Nếu ứng dụng chỉ gọi một hàm trong cùng module và không có phụ thuộc I/O hay nhu cầu thay thế implementation, việc thêm interface tương tự có thể không đem lại giá trị đáng kể.

### 6.3. Phép thử thay đổi tưởng tượng

Để đánh giá abstraction trước khi cam kết lâu dài, thử ba thay đổi nhỏ:

1. **Một yêu cầu mới chỉ ảnh hưởng một consumer.** Abstraction có buộc các consumer khác đổi cùng không?
2. **Đổi chi tiết triển khai bên trong.** Người gọi có phải biết hoặc sửa theo cấu trúc nội bộ không?
3. **Thêm biến thể có thật.** Có thể thêm mà không khiến contract đầy flag, kiểu tùy ý hoặc nhiều ngoại lệ không?

Nếu thay đổi riêng liên tục làm tất cả các bên phải sửa, phạm vi có thể quá rộng. Nếu thêm biến thể hợp lệ đòi hỏi nhân đôi toàn bộ trừu tượng, ranh giới hoặc hợp đồng có thể chưa đúng. Nếu cả ba thay đổi đều dễ thực hiện, đó là tín hiệu tốt, nhưng vẫn cần bằng chứng từ thay đổi thực tế và test.

## 7. Liên hệ với các code smell cần chẩn đoán

| Smell quan sát được | Giả thuyết về trừu tượng | Hướng khảo sát trước khi refactor |
| --- | --- | --- |
| **Long Method** | Một hàm có thể chứa nhiều khái niệm hoặc cấp độ trừu tượng trộn lẫn | Tách các bước có tên và trách nhiệm rõ; tránh biến mọi dòng thành một hàm nhỏ phải nhảy file để đọc |
| **Large Class** | Lớp có thể gộp nhiều lý do thay đổi | Nhóm phương thức theo bất biến và lý do thay đổi; cân nhắc Extract Class khi có ranh giới thật |
| **Duplicate Code** | Một quy tắc có thể đang bị triển khai nhiều lần | So sánh semantics, lý do thay đổi, test và lịch sử sửa; Extract Function nếu các bên thực sự chung hợp đồng |
| **Feature Envy** | Hành vi có thể đặt sai nơi sở hữu dữ liệu và bất biến | Xét Move Method hoặc adapter phù hợp; kiểm tra hướng phụ thuộc và quyền sở hữu dữ liệu |
| **Shotgun Surgery** | Một khái niệm có thể đang phân tán ở nhiều nơi | Dò các file thường sửa cùng vì cùng yêu cầu; gom trách nhiệm về điểm sở hữu thích hợp |

**Không có ánh xạ một-một giữa smell và pattern.** Một Large Class chưa chắc cần tạo service mới; một đoạn Duplicate Code chưa chắc cần generic type; một Feature Envy chưa chắc cần chuyển phương thức vào đối tượng dữ liệu. Refactoring tốt phải giải quyết **nguyên nhân làm thay đổi khó khăn**, chứ không chỉ làm chỉ số static analysis giảm.

## 8. Quy trình quyết định: tạo, thu hẹp, giữ nguyên hay loại bỏ?

~~~mermaid
flowchart TD
    A["Smell hoặc khó khăn khi bảo trì"] --> B["Mô tả ví dụ thay đổi và chi phí thực tế"]
    B --> C{"Các đoạn có cùng ý nghĩa và lý do thay đổi?"}
    C -- "Không hoặc chưa chắc" --> D["Giữ ranh giới riêng, bổ sung bằng chứng"]
    C -- "Có" --> E["Viết rõ trách nhiệm và hợp đồng cần giữ"]
    E --> F["Xác định consumer, chủ sở hữu và phạm vi tối thiểu"]
    F --> G["So sánh mã tại chỗ, hàm chung, interface hoặc giải pháp khác"]
    G --> H{"Lợi ích có vượt chi phí sử dụng và thay đổi?"}
    H -- "Chưa rõ" --> I["Giữ giải pháp đơn giản, theo dõi và thử nghiệm nhỏ"]
    H -- "Có" --> J["Refactor từng bước với test hành vi"]
    J --> K["Đo phạm vi sửa, khả năng hiểu, test và hồi quy"]
    K --> L{"Kết quả tốt hơn trong bối cảnh này?"}
    L -- "Có" --> M["Duy trì và ghi rõ ranh giới"]
    L -- "Không" --> N["Điều chỉnh hoặc hoàn tác abstraction"]
~~~

Các bước sử dụng trong code review:

**Bước 1 — Gắn vấn đề với thay đổi cụ thể.** Nêu một PR gần đây phải sửa nhiều nơi, một lỗi do logic lệch nhau, hoặc một thao tác khó test. Chỉ ghi "code quá dài" chưa đủ.

**Bước 2 — Nêu mục đích và hợp đồng.** Viết câu "trừu tượng này sở hữu X để Y không phải biết Z". Nếu không thể phát biểu rõ, hãy xem lại nhu cầu tạo trừu tượng.

**Bước 3 — Vẽ ranh giới trách nhiệm.** Liệt kê consumer, dữ liệu sở hữu, biến thể thực tế và những việc **nằm ngoài** phạm vi. Kiểm tra tầng phụ thuộc có đúng chiều không.

**Bước 4 — So sánh ít nhất hai phương án.** Thường là giữ mã trực tiếp có tổ chức tốt và trích một hàm/module nhỏ. Chỉ thêm interface/strategy khi có lý do cụ thể để thay implementation hoặc đảo chiều phụ thuộc.

**Bước 5 — Giữ lưới an toàn.** Viết/giữ test cho kết quả, tác dụng phụ và trường hợp biên. Refactor các bước nhỏ, tách việc thay đổi nghiệp vụ ra khỏi việc thay cấu trúc.

**Bước 6 — Quan sát kết quả.** Đánh giá thời gian hiểu và sửa, số điểm chỉnh cùng một lý do, mức phụ thuộc, độ dễ test và lỗi hồi quy. Nếu có ràng buộc hiệu năng, dùng profiler và benchmark trên tải đại diện.

### Phiếu đánh giá một trừu tượng

| Tiêu chí | Câu cần trả lời trước khi chấp nhận |
| --- | --- |
| **Mục đích** | Khái niệm nào được đặt tên? Khó khăn nào được giải quyết? |
| **Ý nghĩa thống nhất** | Các consumer có cùng semantics, bất biến và lý do thay đổi không? |
| **Phạm vi** | Đây là hàm nội bộ, module tính năng, shared library hay API công khai? Vì sao cần rộng đến đó? |
| **Ranh giới** | Ai sở hữu dữ liệu, hành vi và các lỗi? Có lộ chi tiết triển khai ngoài ý muốn không? |
| **Chi phí người gọi** | Có bao nhiêu cờ, bước đăng ký, ép kiểu, mock và tầng gián tiếp mới? |
| **Chi phí tương lai** | Khi thêm một biến thể hoặc sửa một quy tắc, bao nhiêu nơi phải đổi? |
| **Bằng chứng** | Test nào giữ hành vi? PR/bug/measurement nào hỗ trợ giả thuyết cải thiện? |

Phiếu này là công cụ thảo luận chứ không phải bảng chấm điểm tuyệt đối. Một abstraction liên quan đến thanh toán hoặc tương thích dữ liệu phải được xem xét kỹ hơn một tiện ích nội bộ ít rủi ro.

## 9. Bài tập suy luận theo ba trục

### Tình huống A — Interface cho một thao tác đơn giản

Một team tạo **IStringFormatter**, **DefaultStringFormatter**, **StringFormatterFactory** để biến chữ thường thành chữ hoa ở đúng một vị trí. Không có yêu cầu thay đổi chiến lược, không có phụ thuộc I/O và test chỉ cần kiểm tra chuỗi đầu ra.

- **Mục đích:** một phép biến đổi thuần rất nhỏ.
- **Phạm vi:** một caller; chưa có consumer độc lập khác.
- **Chi phí:** thêm nhiều loại, lớp và đường gọi để diễn đạt thao tác vốn rất dễ hiểu.

**Nhận định:** ưu tiên một hàm có tên rõ hoặc lời gọi trực tiếp nếu không cần trừu tượng. Có thể bỏ các lớp gián tiếp sau khi đã bảo toàn hành vi bằng test. Không kết luận mọi interface đơn implementation đều sai; ở đây **chi phí không tương xứng với mục đích**.

### Tình huống B — Hai module cùng xác thực số điện thoại

Checkout và trang hồ sơ khách hàng duy trì cùng một quy tắc chuẩn hóa số điện thoại, từng xảy ra lỗi do mỗi nơi sửa regex khác nhau. Họ thuộc cùng sản phẩm, cùng định dạng số được chấp nhận.

- **Mục đích:** thống nhất quy tắc chuyển đổi và xác thực đầu vào.
- **Phạm vi:** có thể là module validation dùng chung trong ứng dụng; chưa cần service riêng.
- **Chi phí:** thêm hợp đồng và test chung, đổi lại giảm hai implementation dễ lệch nhau.

**Nhận định:** xem xét một module chung có tên, đầu vào và kết quả rõ; làm rõ số điện thoại nội địa/quốc tế, định dạng lưu trữ và thông báo lỗi. Nếu yêu cầu của hai luồng khác nhau, chỉ chia sẻ phần ổn định và giữ rule đặc thù tại từng luồng.

### Tình huống C — Một BaseReport cho mọi loại báo cáo

Đội phát triển tạo **BaseReport** với hơn 20 phương thức ảo và nhiều hook. Báo cáo tài chính và báo cáo hệ thống phải override các phương thức trống hoặc trả kết quả giả vì không dùng đến.

- **Mục đích:** tái sử dụng quy trình tạo báo cáo, nhưng chưa xác định phần hành vi chung thật sự.
- **Phạm vi:** ép nhiều loại báo cáo có lý do thay đổi khác nhau vào cùng hệ phân cấp.
- **Chi phí:** hợp đồng rộng, khó biết hook nào bắt buộc, nguy cơ sửa một lớp ảnh hưởng tất cả.

**Nhận định:** cân nhắc tách các khả năng nhỏ theo trách nhiệm, dùng composition cho những phần dùng chung thật sự và giữ quy trình riêng ở từng loại báo cáo. Đây có thể là dấu hiệu **Large Class** và trừu tượng quá rộng, dù được viết bằng một base class.

## 10. Những ngộ nhận thường gặp

**"Càng nhiều trừu tượng thì càng dễ mở rộng."** Nhiều tầng thường làm tăng số quyết định phải hiểu. Khả năng mở rộng đến từ ranh giới và hợp đồng phù hợp với biến thể thật.

**"DRY nghĩa là không bao giờ được lặp code."** DRY hướng tới tránh nhân bản *tri thức và quy tắc* cần đồng bộ, không phải xóa mọi chuỗi lệnh giống nhau. Hai quy tắc độc lập có thể giống cú pháp mà vẫn nên tách.

**"Tạo interface trước luôn giúp viết test."** Interface giúp khi nó cô lập phụ thuộc hoặc xác định ranh giới có ý nghĩa. Một hàm thuần thường đã dễ test mà không cần mock hay interface.

**"Trừu tượng tổng quát sẽ tiết kiệm công cho yêu cầu tương lai."** Chỉ khi các chiều biến đổi được hiểu đúng. Nhiều option chưa dùng có thể khóa API vào dự đoán sai và khiến yêu cầu thực tế khó triển khai hơn.

**"Giảm số dòng chứng minh chất lượng tăng."** Hãy đánh giá mức độ dễ hiểu, số điểm sửa, tính đúng đắn, ranh giới phụ thuộc và chi phí sử dụng. Một trừu tượng giảm dòng nhưng tăng độ khó debug có thể là bước lùi.

**"Sau khi refactor, không cần xem thêm."** Cần kiểm tra hành vi giữ nguyên và quan sát liệu những lần sửa sau có thật sự dễ hơn; nếu không, xem lại mục đích và phạm vi đã chọn.

## 11. Checklist ngắn trước khi chấp nhận refactoring

- [ ] Có một **mục đích nghiệp vụ/kỹ thuật cụ thể**, không chỉ mong muốn "code đẹp".
- [ ] Những phần định gộp có **cùng semantics và lý do thay đổi**.
- [ ] Hợp đồng mới nói rõ đầu vào, đầu ra, bất biến, lỗi và tác dụng phụ.
- [ ] **Phạm vi nhỏ nhất đủ dùng** đã được cân nhắc, có chủ sở hữu rõ ràng.
- [ ] Không thêm factory, registry, base class, flag hoặc cấu hình nếu chưa có nhu cầu thực.
- [ ] Các thay đổi dự kiến có thể thực hiện mà ít kéo theo consumer không liên quan.
- [ ] Đã so sánh chi phí đọc, dùng API, kiểm thử, thay đổi và vận hành.
- [ ] Test bảo vệ hành vi cũ; các trường hợp biên và ràng buộc thực tế được kiểm chứng.
- [ ] Có bằng chứng hoặc giả thuyết kiểm chứng được về việc trừu tượng giúp bảo trì tốt hơn.

### Ghi nhớ

**Một trừu tượng tốt được đánh giá bằng mục đích rõ, phạm vi đúng và chi phí sử dụng chấp nhận được.** Khi nhận diện code smell, hãy hỏi phần nào thực sự cùng trách nhiệm và sẽ thay đổi cùng nhau, rồi chọn hình thức trừu tượng nhỏ nhất diễn đạt đúng điều đó. Đánh giá bằng test, ngữ cảnh và dữ liệu thay đổi thực tế; đừng dùng số lớp, số interface hay số dòng đã xóa làm thước đo duy nhất.
