# Cân bằng DRY, KISS và YAGNI khi lựa chọn cách tổ chức mã

> **Chương:** Nền tảng thiết kế  
> **Trọng tâm:** Dùng DRY, KISS và YAGNI như ba góc nhìn bổ trợ để xử lý code smell có căn cứ, giảm chi phí bảo trì và không tạo trừu tượng chỉ vì dự đoán tương lai.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **DRY** (Don't Repeat Yourself), **KISS** (Keep It Simple, Stupid) và **YAGNI** (You Aren't Gonna Need It) theo mục tiêu thiết kế, thay vì diễn giải thành khẩu hiệu tuyệt đối.
2. Phân biệt **trùng lặp kiến thức/quy tắc** với những đoạn mã giống cú pháp nhưng có ngữ nghĩa và lý do thay đổi khác nhau.
3. Nhận diện khi một trừu tượng chung giúp giảm **Duplicate Code** và **Shotgun Surgery**, và khi nó tạo thêm sự gián tiếp, ràng buộc hoặc điều kiện cấu hình khó hiểu.
4. Sử dụng **yêu cầu hiện tại, bằng chứng về thay đổi, test và chi phí bảo trì** để cân bằng ba nguyên tắc trong tình huống thực tế.
5. Chọn refactoring vừa đủ, giữ hành vi và tránh tối ưu cơ học theo số dòng, số lớp hoặc số chỗ trùng code.

## 1. Ba nguyên tắc giải quyết ba câu hỏi khác nhau

Trong thiết kế phần mềm, chúng ta thường phải trả lời cùng lúc:

- **DRY:** Một thông tin hoặc quyết định nghiệp vụ có đang được biểu diễn ở nhiều nơi độc lập và dễ lệch nhau khi thay đổi không?
- **KISS:** Với yêu cầu đã biết, có cách biểu diễn nào rõ hơn, ít quy tắc và ít phụ thuộc phải hiểu hơn không?
- **YAGNI:** Thành phần, cấu hình hay khả năng mở rộng này có thực sự cần cho một yêu cầu hiện có hoặc đã được xác nhận không?

Ba nguyên tắc có mục tiêu chung là giúp phần mềm dễ hiểu, sửa đổi và kiểm chứng. Tuy nhiên, áp dụng máy móc có thể làm chúng **xung đột bề ngoài**:

- Cố gộp mọi đoạn giống nhau theo DRY có thể tạo một hàm nhiều cờ, vi phạm tính dễ hiểu mà KISS hướng tới.
- Cố làm từng hàm ngắn nhất theo KISS có thể để cùng chính sách bị sao chép, khiến một lần thay đổi thành Shotgun Surgery.
- Cố chuẩn bị sẵn mọi dạng plugin hoặc strategy “để sau này dùng” có thể đi ngược YAGNI, dù sơ đồ lớp trông linh hoạt.
- Cố diễn giải YAGNI thành “không cần test, validation, xử lý lỗi” là sai: những yêu cầu đúng đắn, an toàn và khả năng vận hành đã tồn tại **không phải tính năng tương lai giả định**.

Một quyết định thiết kế tốt thường trả lời cả ba câu hỏi: **Quy tắc nào có một chủ sở hữu đáng tin? Cách thể hiện hiện tại có dễ theo dõi? Mức khái quát hóa này đã được yêu cầu chưa?**

| Nguyên tắc | Điều cần hạn chế | Không có nghĩa là… | Dấu hiệu quyết định tốt |
| --- | --- | --- | --- |
| **DRY** | Một sự thật, quy tắc hay quyết định bị duy trì độc lập nhiều lần. | Mọi dòng giống nhau phải trích xuất; càng ít trùng văn bản càng tốt. | Sửa một chính sách tại nguồn sở hữu của nó; các nơi dùng nhận kết quả nhất quán. |
| **KISS** | Những nhánh, lớp trung gian, trạng thái và cơ chế làm người đọc mất công không cần thiết. | Giải pháp phải ngắn nhất; bỏ mọi lớp; bỏ kiểm tra hợp lệ. | Người đọc hiểu ý định, luồng dữ liệu và bất biến bằng số lượng khái niệm hợp lý. |
| **YAGNI** | Xây trước tính năng, khả năng cấu hình hoặc điểm mở rộng chưa có nhu cầu xác nhận. | Chỉ giải quyết “happy path”; bỏ thiết kế dài hạn, test hoặc rủi ro hiện tại. | Chỉ thêm độ linh hoạt khi có nhu cầu và bằng chứng đủ để lựa chọn hợp đồng đúng. |

**Điểm nối với code smell:** một smell chỉ là tín hiệu cho thấy nên điều tra. Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery không tự động kết luận cần tách lớp hay tạo framework. Ba nguyên tắc giúp đặt câu hỏi về **trách nhiệm, mức đơn giản và thời điểm cần trừu tượng hóa**.

## 2. DRY: tránh lặp lại tri thức, không chỉ tránh hai đoạn giống chữ

Ý chính của DRY là một phần **kiến thức có thẩm quyền** nên được biểu diễn rõ và nhất quán. Trong code, kiến thức đó có thể là ngưỡng tính phí, bất biến trạng thái, chính sách ưu đãi, quy tắc quy đổi hoặc hợp đồng API.

### 2.1. Trùng lặp văn bản và trùng lặp quyết định khác nhau

Xét hai biểu thức:

~~~typescript
const loyaltyCredit = Math.floor(orderTotalVnd * 0.05);
const lateCancellationFee = Math.floor(bookingPriceVnd * 0.05);
~~~

Hai dòng có cú pháp gần giống, cùng tỷ lệ 5%. Nhưng **điểm thưởng thành viên** và **phí hủy trễ** có thể do hai chính sách khác nhau quản lý, thay đổi độc lập và có quy tắc làm tròn khác nhau sau này. Trích xuất một hàm **calculateFivePercent()** dùng chung sẽ ghép hai khái niệm không cùng trách nhiệm.

Ngược lại, nếu cùng một **điều kiện hủy đặt chỗ** được chép vào API hủy và email thông báo, một thay đổi về thời hạn hoàn tiền có thể khiến khách hàng nhận số tiền khác với số tiền thực hoàn. Đó là **trùng lặp quyết định nghiệp vụ** đáng chú ý, dù hai đoạn code có thể không giống từng ký tự.

Để phân biệt, hãy hỏi:

1. Hai nơi có đang trả lời **cùng một câu hỏi nghiệp vụ** không?
2. Nếu yêu cầu thay đổi, chúng có **phải thay đổi cùng nhau vì một lý do** không?
3. Chúng có cùng điều kiện biên, ngoại lệ, thời điểm hiệu lực và hợp đồng kết quả không?
4. Ai có quyền xác nhận quy tắc: cùng một chủ sở hữu miền hay hai nhóm độc lập?

Nếu câu trả lời cho những câu hỏi này khác nhau, việc hợp nhất chỉ vì giống cú pháp có thể làm thiết kế khó thay đổi hơn.

### 2.2. DRY không nhất thiết đồng nghĩa với tạo một lớp mới

Một nguồn quyết định chung có thể được biểu diễn bằng:

- Một **hàm thuần** mang tên chính sách.
- Một **value object** sở hữu bất biến của giá trị.
- Một **domain service** khi chính sách không thuộc riêng một entity.
- Một bảng quy tắc hoặc cấu hình có kiểm chứng, khi nghiệp vụ thật sự dùng dữ liệu để định nghĩa quy tắc.
- Một giá trị đã được **tính và chốt một lần**, rồi truyền cho những nơi chỉ cần hiển thị hoặc lưu trữ.

Chọn cách đơn giản nhất đáp ứng ranh giới trách nhiệm. Không có yêu cầu nào buộc mọi quy tắc nhỏ phải có interface, factory và dependency injection.

### 2.3. Sao chép có thể là lựa chọn có chủ đích

Trong giai đoạn hiểu yêu cầu, hai đoạn ngắn tương tự nhưng thuộc **hai bối cảnh nghiệp vụ** chưa rõ có thể được giữ riêng để quan sát chúng tiến hóa. Việc tạo một hàm chung quá sớm sẽ khiến một thay đổi ở miền A vô tình tác động miền B.

Đôi khi người ta dùng quy tắc kinh nghiệm “đợi sự lặp lại rõ hơn rồi mới trích xuất”. Đây chỉ là **heuristic**, không phải quy định phải đợi đúng ba bản sao. Nếu cùng một quy tắc quan trọng bị sao chép hai nơi và đã gây lỗi, cần xử lý ngay. Nếu ba đoạn giống nhau nhưng khác ngữ nghĩa, vẫn không nên ép hợp nhất.

## 3. KISS: đơn giản theo cách người bảo trì hiểu và thay đổi hệ thống

KISS đề cao cách giải quyết **dễ suy luận nhất đối với yêu cầu thực tế**. “Đơn giản” không thể chỉ đo bằng độ ngắn của file hay số lớp ít nhất.

Ví dụ, hai cách viết điều kiện sau có kết quả tương đương trong phạm vi boolean được cho:

~~~typescript
// Khó nhìn thấy mục đích nếu dùng nhiều ký hiệu và lồng điều kiện.
const canRefund = !(daysUntilEvent < 1 || isAlreadyRefunded);

// Thể hiện điều kiện nghiệp vụ theo tên biến.
const withinRefundWindow = daysUntilEvent >= 1;
const canRefundClearly = withinRefundWindow && !isAlreadyRefunded;
~~~

Cách thứ hai dài hơn về số ký tự nhưng giúp nhận diện **cửa sổ hoàn tiền** và **điều kiện chưa hoàn trước đó**. Ngược lại, nếu tách một phép so sánh rất nhỏ thành bảy lớp, người đọc phải chuyển qua nhiều file để tìm một câu trả lời.

### 3.1. Độ đơn giản có nhiều mặt

| Mặt cần cân nhắc | Câu hỏi kiểm tra |
| --- | --- |
| **Ý nghĩa miền** | Tên hàm, kiểu dữ liệu và đối tượng có mô tả đúng khái niệm nghiệp vụ không? |
| **Luồng điều khiển** | Người đọc có theo dõi được trường hợp thường, trường hợp biên và lỗi không? |
| **Luồng dữ liệu** | Input, trạng thái và kết quả có rõ ràng? Có tác dụng phụ ẩn không? |
| **Phụ thuộc** | Muốn hiểu một thay đổi có phải nhảy qua nhiều tầng trung gian không? |
| **Khả năng test** | Quy tắc có thể kiểm chứng riêng mà không cần dựng cả hệ thống không? |
| **Tính thay đổi cục bộ** | Một quyết định nghiệp vụ mới có cần sửa nhiều nơi không liên quan không? |

Một giải pháp có thể nhiều dòng hơn nhưng đơn giản hơn theo những tiêu chí trên. Ngược lại, việc đưa tất cả vào một hàm dài có thể nhìn “ít thành phần” nhưng che khuất trách nhiệm.

### 3.2. KISS không loại bỏ phức tạp bắt buộc của bài toán

Nếu chính sách hoàn tiền phân biệt các mốc thời gian, trạng thái giao dịch, điều kiện coupon và loại vé, hệ thống cần biểu diễn những phân biệt này. Xóa các nhánh chỉ để giảm cyclomatic complexity có thể làm sai nghiệp vụ.

KISS ở đây có nghĩa **mô hình hóa các trường hợp rõ nhất có thể**: một bảng quyết định, vài điều kiện được đặt tên, enum trạng thái hoặc những policy riêng khi chúng có lý do thay đổi độc lập. KISS không yêu cầu “tránh mọi abstraction”; đôi khi một abstraction đúng làm mã **dễ suy nghĩ hơn**.

## 4. YAGNI: trì hoãn những khả năng chưa được chứng minh là cần thiết

YAGNI khuyên không hiện thực tính năng và điểm mở rộng chỉ vì “có thể sau này dùng”. Dự đoán tương lai thường không đủ chính xác để chọn đúng API, biến thể và cấu hình; thiết kế sớm dễ đóng băng một mô hình chưa hiểu rõ.

Ví dụ, ứng dụng mới chỉ hỗ trợ một chính sách hoàn tiền đã được xác nhận. Ta chưa có yêu cầu chọn policy theo quốc gia, nhà cung cấp hay phiên bản hợp đồng. Hệ thống như sau có thể quá sớm:

~~~text
RefundPolicyFactory
  -> RefundPolicyProviderRegistry
     -> RefundPolicyResolver
        -> RefundPolicyStrategy
           -> AbstractRefundPolicy
              -> DefaultRefundPolicy
~~~

Nếu mỗi tầng chỉ chuyển tiếp lời gọi, người bảo trì phải đi qua nhiều khái niệm trong khi chỉ có **một quy tắc hiện hành**. Một hàm miền có tên rõ và test tốt thường đủ để bắt đầu.

Nhưng nếu hệ thống **đang** phục vụ hai loại hợp đồng hoàn tiền có quy tắc khác nhau, hoặc yêu cầu pháp lý buộc lưu phiên bản quy tắc theo thời điểm giao dịch, việc biểu diễn biến thể/phiên bản **không còn là suy đoán**. Khi đó trừu tượng hóa có thể được chứng minh bằng nhu cầu hiện tại.

### 4.1. YAGNI khác với bỏ qua nền tảng chất lượng

Không nên dùng YAGNI làm lý do bỏ:

- **Test** cho điều kiện biên, bất biến và lỗi đã có trong yêu cầu.
- **Validation** và quản lý dữ liệu không tin cậy.
- **Transaction/idempotency** khi hệ thống thực sự có xử lý đồng thời hoặc retry.
- **Quan sát và khả năng phục hồi** cần thiết theo mức vận hành cam kết.
- **Khả năng tương thích** và lưu phiên bản khi dữ liệu/hợp đồng đã có ràng buộc đó.

Những điều này đáp ứng ràng buộc thực tế, không phải “tiện ích tương lai”. YAGNI chỉ giúp từ chối các nhánh mở rộng **chưa có giá trị và chưa có bằng chứng**.

### 4.2. Trì hoãn quyết định mà vẫn giữ cửa thay đổi

Không xây trước mọi tính năng không đồng nghĩa với tự khóa mình trong thiết kế cứng. Một hàm thuần nhận input rõ, trả kết quả có kiểu và được test tốt đã tạo **ranh giới dễ thay thế** nếu chính sách thật sự thay đổi.

Có thể dùng một **seam đơn giản** (điểm thay thế) tại nơi phụ thuộc tác động bên ngoài: ví dụ inject clock để kiểm thử thời hạn, inject gateway để test lỗi mạng. Đây là nhu cầu kiểm thử/hành vi hiện hữu; không nhất thiết cần hệ thống plugin tổng quát.

## 5. Ví dụ xuyên suốt: chọn cách tổ chức chính sách hoàn tiền

Giả sử nền tảng đặt chỗ có chính sách minh họa sau:

1. Nếu yêu cầu hủy được chấp nhận **từ 7 ngày trước sự kiện trở lên**, hoàn **100%** giá vé.
2. Nếu còn **ít nhất 1 ngày nhưng dưới 7 ngày**, hoàn **50%** giá vé; phần lẻ tiền đồng được làm tròn xuống.
3. Nếu **dưới 1 ngày**, không hoàn tiền.
4. Chỉ hủy ở trạng thái đủ điều kiện; giao dịch đã hoàn tiền không được tạo yêu cầu hoàn trùng.

Ba mốc này là **quy tắc giả định của bài học**, không phải quy định áp dụng cho mọi nền tảng. Trong hệ thống thật, “ngày” phải được định nghĩa theo múi giờ và thời điểm cắt; trạng thái thanh toán, phí giao dịch và hợp đồng có thể thay đổi khoản hoàn. Ở đây, **daysUntilEvent** và giá vé đã được đầu vào chuẩn hóa để minh họa quyết định thiết kế.

### 5.1. Trạng thái ban đầu: hai nơi duy trì cùng quy tắc

Hai thành phần sau tự tính số tiền hoàn:

~~~typescript
type Booking = {
  priceVnd: number;
  daysUntilEvent: number;
};

class CancellationController {
  refundAmount(booking: Booking): number {
    if (booking.daysUntilEvent >= 7) return booking.priceVnd;
    if (booking.daysUntilEvent >= 1) {
      return Math.floor(booking.priceVnd / 2);
    }
    return 0;
  }
}

class RefundEmailBuilder {
  amountShown(booking: Booking): number {
    if (booking.daysUntilEvent >= 7) return booking.priceVnd;
    if (booking.daysUntilEvent >= 1) {
      return Math.floor(booking.priceVnd * 0.5);
    }
    return 0;
  }
}
~~~

**Quan sát:** hai nơi tính cùng một quyết định với biểu thức khác chữ ở nhánh 50%. Đây có thể là **Duplicate Code theo ngữ nghĩa**. Nếu phải sửa cả controller lẫn email khi thay thời hạn hoàn tiền, nó còn tạo rủi ro **Shotgun Surgery**.

**Giả thuyết:** quyền quyết định số tiền hoàn nằm sai ở các thành phần giao tiếp và hiển thị. Phần mềm cần một nguồn chính sách hoàn tiền; email chỉ hiển thị **kết quả đã được hệ thống quyết định**.

**Cần xác nhận trước khi sửa:** email này có phải thông báo cho cùng một giao dịch hoàn tiền đã chốt không? Nếu là email quảng bá “ước tính số tiền có thể hoàn”, nó có thể dùng chính sách ở thời điểm khác. Hai loại thông điệp không nên tự động được xem là cùng hợp đồng.

### 5.2. DRY gợi ý tập trung quyết định; KISS gợi ý cách diễn đạt tối thiểu

Nếu đã xác nhận đây là cùng quy tắc, bắt đầu từ một hàm thuần:

~~~typescript
type RefundInput = {
  priceVnd: number;
  daysUntilEvent: number;
};

function quoteRefund(input: RefundInput): number {
  if (input.daysUntilEvent >= 7) return input.priceVnd;
  if (input.daysUntilEvent >= 1) {
    return Math.floor(input.priceVnd / 2);
  }
  return 0;
}
~~~

Hàm có ba trường hợp với ý nghĩa rõ; không cần một hệ thống class hierarchy chỉ để chọn giữa ba nhánh. Đây là cách **DRY** (một nơi giữ quy tắc) và **KISS** (một phép tính dễ hiểu) có thể cùng được đáp ứng.

Tuy nhiên, email xác nhận giao dịch hoàn tiền **không nên gọi lại chính sách trên dữ liệu có thể đã thay đổi**. Nếu thời gian trôi qua hoặc chính sách được cập nhật giữa lúc duyệt hủy và gửi email, tính lại có thể tạo số tiền sai lệch. Một thiết kế thích hợp hơn là:

~~~typescript
type RefundDecision = {
  bookingId: string;
  amountVnd: number;
  policyVersion: string;
};

class CancellationService {
  constructor(private readonly refunds: RefundRepository) {}

  cancel(booking: Booking & { id: string }): RefundDecision {
    const amountVnd = quoteRefund({
      priceVnd: booking.priceVnd,
      daysUntilEvent: booking.daysUntilEvent
    });

    // Minh họa ý định lưu kết quả đã chốt; phiên bản chính sách
    // và thao tác chống hoàn trùng cần được bảo đảm ở hệ thống thực.
    return this.refunds.recordDecision({
      bookingId: booking.id,
      amountVnd,
      policyVersion: "v1"
    });
  }
}

class RefundEmailBuilder {
  amountShown(decision: RefundDecision): number {
    return decision.amountVnd;
  }
}
~~~

Trong ví dụ, **RefundRepository** là hợp đồng phụ trợ của hệ thống, chưa khai báo để tránh kéo chi tiết lưu trữ vào bài. Hàm **recordDecision** tượng trưng cho thao tác ghi quyết định đã được kiểm soát; mã minh họa không xử lý toàn bộ điều kiện hủy, xác thực quyền, tranh chấp hay đồng thời.

Nhìn theo ba nguyên tắc:

| Câu hỏi | Cách giải quyết |
| --- | --- |
| **DRY:** Ai quyết định tiền hoàn? | Chỉ **quoteRefund** định nghĩa chính sách; service lưu **RefundDecision** để các kênh khác tiêu thụ. |
| **KISS:** Phải hiểu bao nhiêu khái niệm để theo dõi? | Một hàm tính, một kết quả đã chốt, một dịch vụ điều phối lưu quyết định. |
| **YAGNI:** Có cần strategy cho 12 loại chính sách giả định? | Chưa. Trước mắt chỉ có chính sách v1 đã xác nhận; chưa xây registry, dynamic plugin hay trình biên dịch quy tắc. |

**Lưu ý:** Việc ghi **policyVersion** ở đây có ý nghĩa khi phải tra cứu chính sách đã áp dụng cho giao dịch hoặc hệ thống có nghĩa vụ kiểm toán. Nếu sản phẩm chưa có yêu cầu này, không nên tự ý coi cấu trúc trên là thiết kế bắt buộc. Có thể bắt đầu với kết quả đã chốt tối thiểu và thêm version khi chính sách/tuân thủ yêu cầu.

### 5.3. Test phải bảo vệ quy tắc, đặc biệt quanh ranh giới

Các ca đáng kiểm tra bao gồm ngày 7, ngay dưới ngày 7, ngày 1, ngay dưới ngày 1 và giá vé lẻ. Ví dụ Jest/Vitest:

~~~typescript
describe("quoteRefund", () => {
  it.each([
    [7, 101, 101],
    [6, 101, 50],
    [1, 200, 100],
    [0, 200, 0],
    [-1, 200, 0]
  ])("day %s, price %s -> refund %s", (days, price, expected) => {
    expect(quoteRefund({
      priceVnd: price,
      daysUntilEvent: days
    })).toBe(expected);
  });
});
~~~

Hàm giả định **priceVnd** không âm và đã được chuẩn hóa; nếu input từ bên ngoài chưa được kiểm tra, hệ thống cần validation ở ranh giới thích hợp hoặc tại chính hợp đồng policy. Đặc biệt, phép tính **daysUntilEvent** cần được xác nhận: làm tròn số ngày không đúng có thể làm sai thời hạn, dù hàm quoteRefund có test nhánh đầy đủ.

Test trước/sau refactor phải khớp kết quả. Nếu đồng thời thay chính sách hoàn 50% thành 60%, đó là **thay đổi nghiệp vụ**, cần phân biệt với việc chuyển cấu trúc để khi test thất bại ta biết nguyên nhân.

### 5.4. YAGNI không ngăn ta thêm khả năng đã cần

Giả sử sáu tháng sau nền tảng **thực sự** có hai loại vé: **Standard** với quy tắc trên và **Flexible** cho phép hoàn toàn bộ đến sát giờ sự kiện. Khi yêu cầu này được xác nhận, một mô hình biến thể có thể hợp lý:

~~~typescript
type TicketType = "STANDARD" | "FLEXIBLE";

function quoteRefundForTicket(
  ticketType: TicketType,
  input: RefundInput
): number {
  if (ticketType === "FLEXIBLE") {
    return input.daysUntilEvent >= 0 ? input.priceVnd : 0;
  }
  return quoteRefund(input);
}
~~~

Trong trường hợp chỉ có hai biến thể, điều kiện rõ ràng có thể vẫn đủ đơn giản. Nếu mỗi biến thể có nhiều quy tắc phức tạp và được phát triển độc lập, **Strategy**, bảng chính sách có kiểm soát hoặc các module riêng sẽ đáng cân nhắc. Lúc này có **bằng chứng về biến thể**, vì vậy xây trừu tượng là một lựa chọn được biện minh, không phải đoán trước.

## 6. Khi ba nguyên tắc có vẻ xung đột

### 6.1. DRY muốn gộp, KISS muốn đơn giản: nên chọn gì?

Hai service có cùng ba dòng code tính giá trị khuyến mãi. Chúng thuộc **hai thị trường** với lịch sử thay đổi độc lập. Gộp thành một hàm có các cờ **market**, **roundingMode**, **promotionType** và **legacyMode** có thể khiến mỗi lần sửa cần suy luận hàng chục tổ hợp.

Ở đây, **chấp nhận một lượng lặp về cú pháp** có thể đơn giản hơn và bảo vệ ranh giới trách nhiệm. DRY không bị bỏ qua nếu hai nơi thực sự biểu diễn **hai quy tắc độc lập**. Nếu có phần tính toán thuần giống nhau về ngữ nghĩa, có thể chia sẻ phép tính nhỏ, còn chính sách giữ riêng.

### 6.2. DRY muốn trích xuất, YAGNI nói đợi: nên chọn gì?

Hai nơi đã nhiều lần bị sửa cùng nhau vì **một quy tắc thuế**. Dù mới có hai bản sao, rủi ro sai lệch đã tồn tại. Gộp quyết định vào một nơi là nhu cầu **hiện tại**, không phải tối ưu tương lai. YAGNI không cản trở refactor này.

Ngược lại, hai khối code trông giống nhau xuất hiện một lần ở prototype, chưa rõ hợp đồng chung và chưa có chi phí bảo trì. Có thể ghi nhận điểm giống nhau và theo dõi thêm, thay vì tạo abstraction sớm. **Không có ngưỡng số lượng bản sao cố định** đủ quyết định thay ngữ cảnh.

### 6.3. KISS muốn ít lớp, YAGNI muốn ít tính năng, nhưng tương lai có thể đổi

Không nên tạo một **PolicyEngineFactory** chỉ vì có người nói “sau này chắc có nhiều cách tính”. Tuy nhiên, việc đặt tên dữ liệu rõ, tách hàm tính khỏi I/O và có test biên thường là thiết kế đơn giản, giúp sửa về sau mà ít rủi ro. Ta có thể **trì hoãn lựa chọn lớn**, vẫn duy trì cấu trúc dễ thay đổi.

### 6.4. Trùng lặp giữa các bounded context

**Order** và **Accounting** có thể đều nhân số lượng với đơn giá, nhưng một bên cần tổng hiển thị, bên kia cần bút toán theo kỳ. Nếu hai miền có định nghĩa khác nhau về điều chỉnh, hoàn tiền và thời điểm chốt, dùng chung một model chỉ vì giảm duplicate code sẽ tạo coupling sai.

Một phép toán cơ bản có thể được chia sẻ khi thật sự bất biến, nhưng **hợp đồng nghiệp vụ và vòng đời** nên giữ theo nơi sở hữu của từng miền. Việc công khai hóa một module dùng chung cũng có chi phí versioning và phối hợp nhóm; đó là một phần quyết định cần tính.

## 7. Khung ra quyết định: từ smell đến refactoring vừa đủ

Thay vì hỏi ngay “cần Extract Class hay Strategy?”, hãy kiểm tra theo thứ tự:

~~~mermaid
flowchart TD
  A["Quan sát code smell và tình huống thay đổi"] --> B["Xác minh quy tắc, bất biến, ranh giới nghiệp vụ"]
  B --> C{"Có cùng một kiến thức cần duy trì ở nhiều nơi?"}
  C -- "Có" --> D["Tìm chủ sở hữu và nguồn quyết định chung"]
  C -- "Chưa rõ/không" --> E["Giữ ranh giới, kiểm tra lý do thay đổi"]
  D --> F["Chọn biểu diễn dễ hiểu nhất cho yêu cầu hiện tại"]
  E --> F
  F --> G{"Có biến thể/điểm mở rộng đã được xác nhận?"}
  G -- "Có" --> H["Thiết kế mức mở rộng cần thiết"]
  G -- "Không" --> I["Giữ cấu trúc tối thiểu, có test hỗ trợ"]
  H --> J["Refactor nhỏ, giữ hành vi, đo lại"]
  I --> J
~~~

### Bước 1 — Chọn một kịch bản bảo trì có thật

Ví dụ: thay thời hạn hủy hoàn 100% từ 7 ngày xuống 5 ngày. Ghi nơi cần sửa và test cần chạy. Điều này cung cấp tiêu chuẩn so sánh tốt hơn đánh giá chung “code xấu”.

### Bước 2 — Tìm nguồn chân lý và lý do thay đổi

Đọc tài liệu yêu cầu, call graph, PR trước, các test và trường dữ liệu liên quan. Phân biệt nơi **đưa ra quyết định**, nơi **điều phối** và nơi **chỉ sử dụng kết quả**.

Nếu cùng một quyết định được tính lại ở nhiều nơi thì DRY gợi ý đưa về chủ sở hữu; nếu nhiều đoạn chỉ tình cờ giống cú pháp, cần cân nhắc giữ riêng.

### Bước 3 — Đánh giá chi phí của abstraction

Với mỗi đề xuất trích xuất, hỏi:

- Abstraction mới có **tên và hợp đồng dễ hiểu** không?
- Nó có phản ánh một khái niệm miền thật không?
- Một người đọc use case có phải chuyển nhiều file hơn trước không?
- Nếu hai nơi dùng chung sau này cần thay đổi khác nhau, phải sửa cấu trúc thế nào?
- Nó có kéo thêm trạng thái, cấu hình, interface hay phụ thuộc không cần thiết không?

Nếu một **helper** nhiều cờ chỉ che giấu hai chính sách độc lập, KISS và DRY theo ngữ nghĩa đều gợi ý không trích xuất.

### Bước 4 — Kiểm tra nhu cầu hiện tại với YAGNI

Tìm yêu cầu đã xác nhận, biến thể đang chạy, lỗi đã xảy ra hoặc thay đổi có kế hoạch cụ thể. Nếu chỉ có dự đoán, chọn thiết kế dễ sửa **khi nhu cầu xuất hiện**, không cần hiện thực trước toàn bộ biến thể.

Đừng quên các ràng buộc thực tế: xác thực, retry, transaction và test có thể là nhu cầu bắt buộc ngay cả khi chưa có yêu cầu tính năng mới.

### Bước 5 — Chọn bước refactor nhỏ và bảo vệ hành vi

Một số hướng xử lý có điều kiện:

| Bằng chứng | Lựa chọn có thể hợp lý | Điều cần tránh |
| --- | --- | --- |
| Một phương thức dài vì trộn điều phối, kiểm tra và quyết định nghiệp vụ. | **Extract Method** để đặt tên bước; **Move Method/Extract Class** khi tìm thấy trách nhiệm độc lập. | Chẻ hàm chỉ để giảm LOC mà không cải thiện luồng hiểu. |
| Lớp lớn chứa nhóm hành vi đổi theo các yêu cầu khác nhau. | **Extract Class** hoặc chia module theo trách nhiệm có cohesion. | Tạo nhiều class nhưng mọi yêu cầu vẫn phải sửa tất cả. |
| Cùng chính sách được sao chép ở nhiều kênh. | Đưa chính sách về hàm/đối tượng miền; nơi dùng nhận kết quả. | Gom cả logic hiển thị, I/O và nghiệp vụ vào một “God Service”. |
| Phương thức lấy sâu dữ liệu đối tượng khác để tự áp chính sách của đối tượng đó. | **Move Method**, value object hoặc domain service tùy quyền sở hữu. | Chuyển toàn bộ orchestration vào entity chỉ vì thấy dấu hiệu Feature Envy. |
| Một thay đổi nhỏ yêu cầu sửa nhiều file vì cùng quyết định. | Nguồn quyết định duy nhất; API truyền kết quả; test hợp đồng. | Xem mọi thay đổi nhiều file đều là Shotgun Surgery. |
| Có hai biến thể phức tạp đã hoạt động, phát triển độc lập. | Strategy, policy riêng, bảng quyết định hoặc module theo biến thể. | Tạo plugin/registry nhiều tầng cho biến thể chưa tồn tại. |

### Bước 6 — Đo lại kết quả bằng kịch bản thay đổi

Sau refactor, mô phỏng yêu cầu đã dùng ở bước 1. Hỏi:

- Có bao nhiêu **nơi độc lập quyết định** cùng một quy tắc?
- Một thay đổi nghiệp vụ có còn khiến nhiều module phải sửa **vì cùng một lý do** không?
- Luồng dữ liệu và nơi phát tác dụng phụ đã rõ hơn chưa?
- Test có bảo vệ điều kiện biên và bất biến không?
- Số lượng lớp trung gian, cấu hình và tham số điều khiển có tăng không cần thiết không?

**Mục tiêu là giảm chi phí và rủi ro khi thay đổi**, không phải đạt một chỉ số đẹp riêng lẻ.

## 8. Các chỉ số và bằng chứng nên dùng

DRY, KISS và YAGNI giúp suy luận; chúng không thay thế kiểm chứng bằng dữ liệu.

| Bằng chứng | Cách sử dụng | Giới hạn |
| --- | --- | --- |
| **Change history / PR** | Tìm các file thường đổi vì cùng một quy tắc, và sự cố do quên cập nhật một bản sao. | Co-change vì đổi tên, format hoặc phát hành chưa nói lên sự trùng lặp trách nhiệm. |
| **Duplicate code report** | Phát hiện những đoạn cần xét xem có cùng ngữ nghĩa không. | Trùng văn bản không đồng nghĩa với trùng quyết định; công cụ cũng bỏ sót trùng ngữ nghĩa. |
| **Cyclomatic/cognitive complexity** | Tìm đoạn có nhiều nhánh/lồng khó đọc để xem khả năng tách bước hoặc bảng quyết định. | Nhánh có thể phản ánh yêu cầu thật; giảm chỉ số không đủ chứng minh thiết kế tốt. |
| **Coupling/cohesion** | Đánh giá class có đang mang nhiều trách nhiệm hay phụ thuộc sai hướng. | Tầng điều phối có fan-out cao có thể hợp lý; thước đo tùy công cụ. |
| **Churn và lỗi sau thay đổi** | Ưu tiên vùng hay đổi, hay sai và có chi phí kiểm thử cao. | Một lỗi đơn lẻ hoặc một tháng có nhiều commit chưa đại diện cho xu hướng. |
| **Test và hành vi chạy thật** | Bảo vệ contract, ca biên, tính nhất quán và sự khác biệt theo phiên bản. | Coverage không bảo đảm assertion đúng; test có thể đang khóa một hành vi sai. |
| **Đối thoại với người hiểu miền** | Phân biệt quy tắc giống nhau nhưng có lý do thay đổi khác. | Cần đối chiếu với tài liệu, hợp đồng và lịch sử sửa đổi. |

Ví dụ về thước đo thực dụng trước/sau khi gom chính sách hoàn tiền:

| Tiêu chí | Trước | Sau kỳ vọng |
| --- | --- | --- |
| Nơi định nghĩa mốc 7 ngày và tỷ lệ hoàn | Controller và email tự tính. | Một policy; email lấy số tiền đã chốt. |
| Rủi ro sai lệch khi đổi mốc | Mỗi nơi có thể bị bỏ sót. | Test policy và integration phát hiện sai lệch; không tính lại ở email. |
| Đọc luồng hủy | Cần hiểu cả điều kiện nghiệp vụ trong tầng web. | Controller/service điều phối; policy diễn đạt quyết định. |
| Số cơ chế trừu tượng | Không có nhưng quy tắc lặp. | Một hàm policy và một kết quả; chưa cần registry/factory. |
| Hành vi với đơn đủ/không đủ điều kiện | Theo yêu cầu hiện hành. | Được giữ nguyên sau refactor. |

Đây là **tiêu chí kỳ vọng để kiểm tra**, không phải kết quả đo thực nghiệm. Trong code thật phải xác nhận bằng test, diff và kịch bản bảo trì trước/sau.

## 9. Bốn tình huống thường gặp trong code review

### Tình huống A — “Có ba bản sao, chắc chắn phải trích xuất”

Ba đội có ba bộ xử lý CSV giống một phần cú pháp, nhưng mỗi đội có quy tắc chấp nhận cột trống và xử lý lỗi khác nhau. Một utility chung với 11 tùy chọn có thể tạo coupling và che mục đích.

**Chẩn đoán:** so sánh hợp đồng input/output, đặc biệt các trường hợp lỗi, và lịch sử thay đổi. Nếu chính sách khác nhau, giữ ranh giới; cân nhắc dùng chung phần **parser thuần** khi thật sự có một hợp đồng kỹ thuật thống nhất. DRY không yêu cầu hợp nhất những khác biệt nghiệp vụ.

### Tình huống B — “Tạo interface ngay để sau này mở rộng”

Ứng dụng chỉ gọi một bộ chuyển đổi thuế đã xác nhận. Một người đề xuất **TaxStrategyFactory**, registry và cấu hình runtime cho hàng chục nhà cung cấp thuế có thể xuất hiện.

**Chẩn đoán:** chưa có biến thể hoặc yêu cầu thay thế động, nên YAGNI gợi ý dùng một policy rõ ràng, có input/output ổn định. Nếu cần giả lập phụ thuộc ngoài để test, một interface nhỏ tại ranh giới I/O có thể có lý do ngay hiện tại. Không nên từ chối hoặc tạo interface chỉ theo khẩu hiệu.

### Tình huống C — “Hàm dài thì cứ tách ra nhiều service”

Hàm xử lý giao dịch vừa tính hạn mức, cập nhật số dư và ghi log. Nếu chuyển toàn bộ nhánh thành 20 service nhỏ nhưng vẫn giữ một chuỗi phụ thuộc chéo, chi phí truy vết có thể tăng.

**Chẩn đoán:** xác định đâu là quy tắc hạn mức, đâu là bất biến số dư, đâu là điều phối transaction. Tách theo **trách nhiệm và ranh giới nhất quán**; giữ những bước phải nguyên tử cùng nhau trong thiết kế kiểm soát giao dịch. KISS đòi rõ ràng, không đơn thuần tăng số method.

### Tình huống D — “Không cần idempotency vì YAGNI”

API thanh toán có webhook có thể gửi lại và người dùng có thể retry. Một developer muốn bỏ kiểm tra yêu cầu trùng để giảm code.

**Chẩn đoán:** cơ chế chống xử lý hai lần là yêu cầu đúng đắn **đang tồn tại**. YAGNI không cho phép bỏ bất biến. Có thể đơn giản hóa cách cài đặt idempotency nếu có bằng chứng, nhưng phải giữ test điều kiện retry, concurrency và hành vi giao dịch.

## 10. Bài tập tự kiểm tra

### Bài 1 — Hai đoạn code giống nhau

Hệ thống đặt vé và hệ thống báo cáo kế toán đều có phép tính **Math.floor(amount * 0.1)**. Đặt vé dùng để tính khuyến mãi, kế toán dùng để trích một khoản dự phòng có quy định riêng.

**Câu hỏi:** DRY có buộc dùng một hàm chung không? Vì sao?

**Gợi ý đáp án:** Không. Hai quyết định có ngữ nghĩa và lý do thay đổi khác nhau. Dùng chung một policy chỉ vì cùng tỷ lệ dễ tạo coupling sai. Nếu có phép toán thuần được dùng chung, cần chứng minh nó có cùng hợp đồng, nhưng chính sách vẫn nên thuộc từng miền.

### Bài 2 — Ngưỡng hoàn tiền bị lệch

API đã cập nhật mốc hoàn 100% từ 7 ngày thành 5 ngày; email vẫn ghi 7 ngày và tính số tiền theo mốc cũ.

**Câu hỏi:** Nguyên tắc nào giúp phát hiện nguyên nhân? KISS và YAGNI ảnh hưởng giải pháp ra sao?

**Gợi ý đáp án:** DRY chỉ ra quyết định hoàn tiền bị duy trì ở nhiều nơi. Gom policy về một nơi, ghi nhận số tiền đã chốt cho giao dịch, để email hiển thị kết quả. KISS hướng đến hàm/contract dễ hiểu; YAGNI giúp tránh dựng hệ thống chiến lược chưa có yêu cầu.

### Bài 3 — Một factory cho một implementation

Module chỉ có một loại policy và một implementation. Toàn bộ đường gọi gồm controller → facade → factory → registry → policy → helper.

**Câu hỏi:** Những bằng chứng nào có thể biện minh hệ thống này? Nếu không có, nên thay đổi thế nào?

**Gợi ý đáp án:** Cần xem có cơ chế thay thế runtime, biến thể đang chạy, ràng buộc tích hợp hoặc lý do kiểm thử hiện tại không. Nếu không, có thể bỏ các tầng chỉ chuyển tiếp, giữ một policy có API rõ và test. Kiểm tra caller trước khi rút gọn để không làm mất hành vi hay ranh giới bắt buộc.

### Bài 4 — Lớp lớn nhưng chỉ đổi cùng nhau

Một lớp xử lý state machine có 200 dòng, các method cùng làm việc trên một trạng thái, thay đổi thường đi cùng một quy tắc và có test chuyển trạng thái đầy đủ.

**Câu hỏi:** Có cần chia thành nhiều class theo KISS không?

**Gợi ý đáp án:** Chưa có đủ cơ sở. KISS không đồng nghĩa với lớp ngắn. Xem nơi nào thật sự khó hiểu, có trách nhiệm độc lập hay trừu tượng diễn đạt tốt hơn không. Việc tách nhiều class có thể làm tăng chi phí chuyển ngữ cảnh trong một máy trạng thái thống nhất.

### Bài 5 — Hai nhà cung cấp thanh toán đang vận hành

Sản phẩm đang dùng **hai** cổng thanh toán với hợp đồng retry và callback khác nhau, mỗi bên có bộ test tích hợp.

**Câu hỏi:** Dùng strategy/adapter có vi phạm YAGNI không?

**Gợi ý đáp án:** Không, vì hai biến thể đang tồn tại. Một hợp đồng chung tại ranh giới phù hợp có thể giúp điều phối độc lập với từng cổng. Cần giữ các khác biệt có ý nghĩa ở adapter và test đúng contract; không xây thêm plugin cho 20 cổng chưa có nhu cầu.

### Bài 6 — Refactoring “thành công” về LOC

Một PR giảm LOC trung bình mỗi method từ 40 xuống 10, nhưng để thay một chính sách cần mở 12 file, thêm các cờ và sửa nhiều test mock.

**Câu hỏi:** Ba nguyên tắc gợi ý nhận xét gì?

**Gợi ý đáp án:** KISS đặt câu hỏi về chi phí gián tiếp mới; DRY kiểm tra chính sách có bị phân tán hoặc sao chép không; YAGNI kiểm tra các lớp và biến thể có nhu cầu thật không. LOC giảm không chứng minh chi phí bảo trì giảm. Nên đánh giá lại bằng kịch bản thay đổi cụ thể và test hành vi.

## 11. Mẫu ghi chú quyết định thiết kế

Khi review một refactoring, có thể ghi ngắn theo mẫu dưới đây để phân biệt **bằng chứng** với **dự đoán**:

| Mục | Câu hỏi cần trả lời |
| --- | --- |
| **Triệu chứng và tác động** | Smell nào được quan sát? Lỗi, khó test hoặc khó sửa nào thực sự xảy ra? |
| **Kịch bản thay đổi** | Yêu cầu cụ thể nào đại diện cho chi phí bảo trì? |
| **Chủ sở hữu quy tắc (DRY)** | Những nơi nào đang biểu diễn cùng một quyết định? Chúng có cùng hợp đồng và lý do thay đổi không? |
| **Độ đơn giản (KISS)** | Phương án nào ít khái niệm và phụ thuộc phải hiểu hơn trong cùng phạm vi yêu cầu? |
| **Nhu cầu hiện tại (YAGNI)** | Những biến thể, điểm mở rộng, ràng buộc nào đã được xác nhận? Những phần nào chỉ đang đoán? |
| **Giả thuyết thay thế** | Code trông giống nhau nhưng có thể thuộc hai miền khác nhau không? Nhiều lớp có thể đang giữ bất biến cần thiết không? |
| **Phương án tối thiểu** | Bước refactor nhỏ nhất xử lý được nguyên nhân là gì? |
| **Bằng chứng và test** | Test nào bảo vệ hành vi; lịch sử thay đổi, chỉ số, người hiểu miền xác nhận điều gì? |
| **Tiêu chí thành công** | Một thay đổi tương tự sau refactor có tập trung hơn, dễ kiểm chứng hơn và ít nguy cơ bỏ sót hơn không? |

## Ghi nhớ

- **DRY** ưu tiên một nguồn đáng tin cho **cùng kiến thức/quy tắc**, không phải loại bỏ mọi chuỗi ký tự giống nhau.
- **KISS** ưu tiên thiết kế dễ suy luận trong bối cảnh thật, không phải ít dòng hoặc ít lớp nhất.
- **YAGNI** ngăn xây trước khả năng chưa có nhu cầu, không phải lý do cắt bỏ kiểm thử, validation hay bất biến đang cần.
- Ba nguyên tắc chỉ có giá trị khi áp dụng **cùng ngữ cảnh nghiệp vụ, lý do thay đổi, test và chi phí phụ thuộc**.
- **Refactoring tốt** thay đổi cấu trúc có kiểm soát, giữ hành vi quan sát được và giúp loại thay đổi có thật trở nên ít rủi ro hơn.

Khi phân vân giữa giữ nguyên, trích xuất hay tạo abstraction mới, hãy hỏi: **“Chúng ta đang cố giữ nhất quán một quyết định hiện có, đang làm nó dễ hiểu hơn, hay đang xây trước một giả định chưa được kiểm chứng?”**. Câu trả lời giúp chọn thiết kế đủ đơn giản ở hiện tại và vẫn có đường tiến hóa khi nhu cầu thực sự xuất hiện.
