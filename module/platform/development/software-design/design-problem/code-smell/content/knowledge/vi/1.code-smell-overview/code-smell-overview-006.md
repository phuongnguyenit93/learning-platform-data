# Mối liên hệ giữa code smell, nợ kỹ thuật và chất lượng nội tại

Trong quá trình phát triển phần mềm, một hệ thống có thể chạy đúng chức năng hôm nay nhưng ngày càng khó sửa trong những lần phát hành tiếp theo. **Code smell** giúp nhận ra dấu hiệu đáng điều tra trong mã nguồn; **nợ kỹ thuật** diễn tả chi phí hoặc rủi ro mà lựa chọn kỹ thuật hiện tại có thể đẩy sang tương lai; còn **chất lượng nội tại** phản ánh mức độ cấu trúc bên trong hỗ trợ việc hiểu, kiểm thử và thay đổi phần mềm.

Bài học thuộc chương **Tổng quan Code Smell** của chủ đề **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mục tiêu của chủ đề là nhận diện những dấu hiệu như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, kiểm chứng chúng bằng ngữ cảnh, test và chỉ số, rồi chọn cách refactoring phù hợp. Điều quan trọng nhất là hiểu **ba khái niệm liên quan chặt chẽ nhưng không đồng nghĩa**: nhìn thấy code smell chưa đủ để kết luận đang có nợ kỹ thuật nghiêm trọng, và xóa một code smell chưa chắc đã cải thiện chất lượng thực tế.

## 1. Ba khái niệm cần phân biệt

### 1.1. Code smell: tín hiệu cần điều tra

Code smell là một đặc điểm quan sát được trong mã nguồn hoặc cách tổ chức mã, gợi ý rằng thiết kế *có thể* chứa vấn đề ảnh hưởng đến việc bảo trì. Một phương thức dài, logic giống nhau xuất hiện ở nhiều nơi, hoặc một lớp thường xuyên phải đọc và xử lý dữ liệu của lớp khác đều có thể là tín hiệu.

Code smell **không phải bằng chứng trực tiếp của lỗi**. Một phương thức dài có thể mô tả một quy trình tuần tự rõ ràng, ít thay đổi và có test tốt. Ngược lại, một phương thức rất ngắn vẫn có thể gây vấn đề nếu nó che giấu phụ thuộc phức tạp hoặc buộc nhiều thành phần phải sửa đồng thời.

Vì vậy, câu hỏi thích hợp là: *Đặc điểm này đang làm khó việc đọc, sửa, kiểm thử hoặc thay đổi mã như thế nào, trong ngữ cảnh cụ thể nào?*

### 1.2. Nợ kỹ thuật: chi phí của một lựa chọn kỹ thuật theo thời gian

Nợ kỹ thuật (technical debt) là cách hình dung những đánh đổi kỹ thuật khiến công việc trong tương lai có thể tốn công hơn hoặc rủi ro hơn. Chẳng hạn, nhóm sao chép một quy tắc tính giá vào hai luồng xử lý để kịp ra mắt. Ở thời điểm đó, quyết định có thể hợp lý; khi quy tắc thay đổi, nhóm phải tìm, sửa và đối chiếu cả hai bản sao.

Ẩn dụ nợ thường có hai thành phần:

- **Khoản gốc (principal):** công sức ước tính cần bỏ ra để cải thiện cấu trúc, test hoặc thiết kế đang gây trở ngại.
- **Tiền lãi (interest):** công sức, độ trễ hoặc rủi ro phát sinh ở những lần sửa đổi tiếp theo vì trở ngại ấy vẫn tồn tại.

Đây là ẩn dụ phục vụ quyết định, không phải khoản tiền có thể đo chính xác từ một chỉ số. Có nợ được **chấp nhận có chủ đích** để thử nghiệm sản phẩm sớm; cũng có nợ hình thành ngoài ý muốn do yêu cầu thay đổi, thiếu hiểu biết miền nghiệp vụ hoặc cấu trúc cũ không còn phù hợp. Một quyết định từng tốt có thể trở thành nợ khi bối cảnh thay đổi.

Không phải mọi code smell đều tạo ra khoản lãi đáng kể: đoạn mã hiếm khi thay đổi có thể ít gây chi phí, còn đoạn mã ngắn nhưng nằm ở luồng thanh toán quan trọng có thể gây rủi ro lớn.

### 1.3. Chất lượng nội tại: khả năng làm việc bền vững với mã nguồn

Chất lượng nội tại (internal quality) là các thuộc tính của thiết kế và mã nguồn mà nhóm phát triển trực tiếp trải nghiệm, ví dụ:

- **Dễ hiểu:** có thể xác định luồng xử lý và ý nghĩa nghiệp vụ mà không cần truy vết qua quá nhiều nơi.
- **Gắn kết trách nhiệm (cohesion):** các thành phần trong cùng mô-đun phục vụ một mục đích rõ ràng.
- **Mức phụ thuộc phù hợp (coupling):** thay đổi ở một nơi ít kéo theo chỉnh sửa không cần thiết ở nhiều nơi.
- **Dễ kiểm thử:** có thể dựng tình huống, quan sát kết quả và phát hiện hồi quy với chi phí hợp lý.
- **Dễ sửa đổi:** có thể bổ sung yêu cầu mới, sửa lỗi hoặc thay thế triển khai mà không làm tăng bất thường phạm vi ảnh hưởng.

Các thuộc tính này khác với **chất lượng bên ngoài** mà người dùng thấy, như tính đúng đắn, độ ổn định và hiệu năng. Phần mềm vẫn có thể đang chạy đúng dù cấu trúc bên trong gây khó khăn khi phát triển. Tuy nhiên, chất lượng nội tại yếu kéo dài có thể khiến lỗi bên ngoài dễ xuất hiện hơn trong các lần thay đổi sau.

| Góc nhìn | Câu hỏi chính | Ví dụ bằng chứng |
| --- | --- | --- |
| Code smell | Trong mã có dấu hiệu cấu trúc nào đáng nghi? | Một quy tắc tính tiền lặp ở nhiều hàm; một thay đổi thường trải qua nhiều lớp |
| Nợ kỹ thuật | Dấu hiệu hoặc quyết định đó làm tăng chi phí, chậm trễ, rủi ro tương lai ra sao? | Các lần đổi quy tắc đều phải sửa nhiều chỗ và từng bỏ sót một chỗ |
| Chất lượng nội tại | Cấu trúc hiện tại giúp hay cản việc hiểu, kiểm thử và thay đổi? | Phạm vi sửa đổi, mức phụ thuộc, độ rõ trách nhiệm, độ tin cậy của test |

## 2. Chúng liên hệ với nhau như thế nào?

Một code smell có thể là **biểu hiện** của thiết kế chưa phù hợp. Nếu biểu hiện ấy khiến những thay đổi sắp tới tốn thêm công hoặc dễ gây lỗi, nhóm có cơ sở để mô tả đó là một khoản nợ kỹ thuật. Khi nguyên nhân nằm ở độ gắn kết, mức phụ thuộc hay khả năng kiểm thử, khoản nợ cũng gợi ý rằng chất lượng nội tại cần được cải thiện.

~~~mermaid
flowchart TD
    A["Quyết định thiết kế và bối cảnh phát triển"] --> B["Đặc điểm cấu trúc mã nguồn"]
    B --> C["Code smell được phát hiện"]
    C --> D["Đối chiếu ngữ cảnh, lịch sử sửa đổi, test và chỉ số"]
    D --> E{"Có trở ngại hoặc rủi ro thay đổi đáng kể?"}
    E -- "Có" --> F["Mô tả khoản nợ kỹ thuật cụ thể"]
    E -- "Chưa có bằng chứng" --> G["Theo dõi và đánh giá lại khi bối cảnh đổi"]
    F --> H["Cân nhắc refactoring, test và ưu tiên thực hiện"]
    H --> I["Cải thiện khả năng hiểu, kiểm thử và thay đổi"]
    I --> D
~~~

Sơ đồ diễn tả **một quá trình đánh giá**, không khẳng định cứ có smell thì chắc chắn có nợ, hay cứ refactor thì mọi thuộc tính chất lượng đều tăng. Chẳng hạn, tách một hàm thành 20 hàm nhỏ đặt ở nhiều file có thể giảm độ dài hàm nhưng khiến luồng xử lý khó theo dõi hơn. Tương tự, đưa hai đoạn mã chỉ *tình cờ* giống nhau vào một abstraction có thể làm các thay đổi độc lập bị ràng buộc với nhau.

Quan hệ còn có chiều ngược lại: nhóm có thể phát hiện nợ kỹ thuật từ **chi phí thay đổi thực tế**, rồi lần ngược về nguyên nhân cấu trúc, kể cả khi mã không có dấu hiệu nổi bật theo các ngưỡng tự động.

## 3. Các code smell thường ảnh hưởng đến nợ kỹ thuật ra sao?

| Code smell | Dấu hiệu thường thấy | Chi phí/rủi ro có thể phát sinh | Cần kiểm chứng trước khi sửa |
| --- | --- | --- | --- |
| **Long Method** | Một hàm làm nhiều bước, chứa nhiều nhánh hoặc khái niệm nghiệp vụ | Khó hiểu từng quy tắc, khó cô lập test, dễ sửa nhầm hành vi khác | Các nhánh có phục vụ trách nhiệm khác nhau không? Test có bao phủ trường hợp quan trọng không? |
| **Large Class** | Một lớp chứa nhiều nhóm dữ liệu và hành vi ít liên quan | Thay đổi một chức năng dễ ảnh hưởng chức năng khác; xung đột khi nhiều người sửa cùng lớp | Các nhóm phương thức có cùng lý do thay đổi không? Mức gắn kết có thực sự thấp không? |
| **Duplicate Code** | Quy tắc hoặc thuật toán tương tự được duy trì ở nhiều nơi | Sửa thiếu một bản sao, logic dần lệch nhau, tăng chi phí kiểm thử | Hai đoạn có cùng ý nghĩa và sẽ thay đổi cùng nhau không, hay chỉ giống cú pháp? |
| **Feature Envy** | Phương thức liên tục truy cập dữ liệu của đối tượng khác để tự quyết định hành vi | Rò rỉ chi tiết biểu diễn; sửa cấu trúc dữ liệu phải chỉnh ở nhiều nơi | Đối tượng nào thực sự sở hữu quy tắc? Di chuyển hành vi có tạo phụ thuộc vòng không? |
| **Shotgun Surgery** | Một thay đổi nghiệp vụ nhỏ phải sửa rải rác nhiều class/file | Tăng phạm vi thay đổi, thời gian review và nguy cơ bỏ sót | Lịch sử commit/PR có cho thấy một lý do thay đổi lặp lại trên nhiều thành phần không? |

Một hệ thống có thể xuất hiện **nhiều smell cùng lúc**. Ví dụ, quy tắc giá nằm trong một Large Class, được sao chép ở vài luồng (Duplicate Code); mỗi lần đổi giá phải sửa nhiều nơi (Shotgun Surgery). Nếu nhóm chỉ tách lớp mà vẫn để quy tắc phân tán, chi phí thay đổi có thể chưa giảm.

## 4. Tình huống xuyên suốt: quy tắc giảm giá VIP

Giả sử hệ thống bán hàng có hai luồng: tính tiền khi thanh toán và hiển thị số tiền trên hóa đơn. Cả hai cùng áp dụng giảm giá VIP 10%. Số tiền được lưu bằng **đơn vị nhỏ nhất của tiền tệ** (ví dụ cent), và tỷ lệ giảm được biểu diễn bằng điểm cơ bản (basis point, 10.000 điểm = 100%) để tránh phải lưu tiền dưới dạng số thập phân.

### 4.1. Trước: cùng quy tắc ở hai nơi

~~~ts
type Tier = "standard" | "vip";
type Order = { subtotalCents: number; tier: Tier };

function checkoutPayableCents(order: Order): number {
  const discountBps = order.tier === "vip" ? 1000 : 0;
  return Math.round(
    (order.subtotalCents * (10_000 - discountBps)) / 10_000
  );
}

function invoicePayableCents(order: Order): number {
  const discountBps = order.tier === "vip" ? 1000 : 0;
  return Math.round(
    (order.subtotalCents * (10_000 - discountBps)) / 10_000
  );
}
~~~

Đây là ứng viên **Duplicate Code** vì hai hàm thực hiện cùng quy tắc nghiệp vụ. Khi khuyến mại VIP thay đổi, người sửa có thể cập nhật checkout nhưng quên invoice. Nếu việc này đã xảy ra hoặc lịch sử sửa đổi cho thấy nhiều lần phải cập nhật cả hai nơi, nhóm có thêm bằng chứng về **nợ kỹ thuật**: mỗi lần đổi chính sách phải trả thêm chi phí tìm kiếm, đồng bộ và kiểm tra.

Tuy nhiên, cần xác nhận hai luồng **thực sự dùng cùng quy tắc**. Nếu hóa đơn phải giữ nguyên tỷ lệ tại thời điểm giao dịch, còn checkout dùng tỷ lệ khuyến mại hiện hành, gom hai hành vi vào một hàm dùng chung một cách máy móc sẽ làm sai miền nghiệp vụ. Khi đó, mô hình phù hợp có thể là lưu chính sách đã áp dụng vào giao dịch rồi tách rõ trách nhiệm.

### 4.2. Sau: một nơi sở hữu phép tính

Khi đã xác nhận hai luồng cùng dùng quy tắc, có thể thực hiện **Extract Function** để phép tính được định nghĩa một lần:

~~~ts
type Tier = "standard" | "vip";
type Order = { subtotalCents: number; tier: Tier };

function payableCents(order: Order): number {
  const discountBps = order.tier === "vip" ? 1000 : 0;
  return Math.round(
    (order.subtotalCents * (10_000 - discountBps)) / 10_000
  );
}

export function checkoutPayableCents(order: Order): number {
  return payableCents(order);
}

export function invoicePayableCents(order: Order): number {
  return payableCents(order);
}
~~~

Hai hàm công khai vẫn giữ vai trò riêng cho từng luồng, nhưng cùng gọi một phép tính. Ví dụ test với Vitest:

~~~ts
import { describe, expect, it } from "vitest";
import {
  checkoutPayableCents,
  invoicePayableCents,
} from "./pricing";

describe("Quy tắc tính tiền hiện hành", () => {
  it("giảm 10% cho VIP ở cả hai luồng", () => {
    const order = { subtotalCents: 10_000, tier: "vip" } as const;
    expect(checkoutPayableCents(order)).toBe(9_000);
    expect(invoicePayableCents(order)).toBe(9_000);
  });

  it("giữ nguyên giá với khách tiêu chuẩn", () => {
    const order = { subtotalCents: 10_000, tier: "standard" } as const;
    expect(checkoutPayableCents(order)).toBe(10_000);
    expect(invoicePayableCents(order)).toBe(10_000);
  });

  it("giữ quy tắc làm tròn ở số tiền lẻ", () => {
    const order = { subtotalCents: 105, tier: "vip" } as const;
    expect(checkoutPayableCents(order)).toBe(95);
    expect(invoicePayableCents(order)).toBe(95);
  });
});
~~~

**Ranh giới quan trọng:** chuyển phép tính vào hàm chung mà vẫn giữ giảm giá 10% là *refactoring* vì chủ đích không đổi hành vi quan sát được. Thay tỷ lệ từ 10% sang 15% là *thay đổi yêu cầu nghiệp vụ* và cần test kỳ vọng mới, nên thực hiện như một bước riêng. Với hệ thống thật, phải kiểm thử thêm dữ liệu không hợp lệ, chính sách theo thời điểm, quy tắc làm tròn tiền tệ và tích hợp giữa các luồng.

### 4.3. Điều gì thực sự được cải thiện?

Ở ví dụ này, lợi ích mong đợi không nằm ở việc giảm vài dòng code. Lợi ích là **một lý do thay đổi có một điểm quản lý rõ ràng**, giảm nguy cơ lệch chính sách và giúp test phép tính tập trung. Đây là cải thiện về tính dễ thay đổi, khả năng kiểm thử và độ gắn kết trách nhiệm; từ đó giảm phần chi phí tương lai vốn được xem như "tiền lãi" nợ kỹ thuật.

Muốn kết luận hiệu quả, nhóm cần quan sát các lần đổi quy tắc tiếp theo: còn phải sửa nhiều nơi không, test có bắt lỗi lệch hóa đơn không, có phát sinh phụ thuộc mới hay không. Việc hết cảnh báo Duplicate Code của công cụ phân tích chỉ là một tín hiệu bổ sung.

## 5. Từ dấu hiệu đến bằng chứng: không đánh giá bằng số dòng đơn lẻ

Công cụ static analysis có thể gợi ý nơi cần xem xét, nhưng **ngưỡng số học không thay thế đánh giá thiết kế**. Một hàm 80 dòng có thể rõ ràng hơn tám hàm với luồng điều khiển phân tán; độ bao phủ test cao không đảm bảo test kiểm tra đúng quy tắc.

Khi xem một code smell, hãy kết hợp ít nhất ba nhóm bằng chứng:

1. **Cấu trúc mã:** độ phức tạp nhánh, độ dài phương thức, khối mã lặp, quan hệ phụ thuộc, trách nhiệm và độ gắn kết giữa các thành phần. Đây là gợi ý *nơi có thể có vấn đề*.
2. **Lịch sử và công việc thực tế:** tần suất sửa, số file thường phải thay đổi cùng nhau, các PR sửa cùng một quy tắc, lỗi hồi quy, thời gian tìm hiểu/review. Đây là gợi ý *vấn đề đang gây chi phí ra sao*.
3. **Khả năng xác minh hành vi:** unit test, integration test, các ca biên, test mô tả hành vi hiện có (characterization tests), khả năng dựng dữ liệu và mức phụ thuộc môi trường. Đây là gợi ý *có thể cải thiện an toàn hay không*.

Ví dụ, một file có độ phức tạp cao nhưng ba năm không chỉnh sửa có thể có mức ưu tiên thấp trong một sản phẩm ổn định. Trong khi đó, một file không dài nhưng được sửa mỗi tuần, thường đi kèm lỗi hồi quy hoặc yêu cầu cập nhật năm nơi có thể là điểm nóng đáng xử lý sớm. Với thành phần ảnh hưởng trực tiếp đến bảo mật, thanh toán hoặc tính toàn vẹn dữ liệu, **mức nghiêm trọng khi lỗi xảy ra** cũng có thể nâng ưu tiên dù tần suất sửa không cao.

Các chỉ số nên được hiểu cùng bối cảnh:

| Bằng chứng/chỉ số | Giúp trả lời | Giới hạn cần nhớ |
| --- | --- | --- |
| Độ phức tạp cyclomatic / cognitive complexity | Luồng điều kiện có khó lần theo, khó tạo test không? | Không đo trực tiếp mức đúng đắn hoặc ý nghĩa nghiệp vụ |
| Tỷ lệ mã lặp, số vị trí chứa cùng quy tắc | Có khả năng sửa thiếu bản sao không? | Mã giống cú pháp chưa chắc nên gộp về một abstraction |
| Change frequency, code churn, hotspot | Thành phần nào vừa phức tạp vừa thường xuyên thay đổi? | Ít commit không đồng nghĩa ít rủi ro; giai đoạn dự án ảnh hưởng số liệu |
| File thường sửa cùng nhau, change amplification | Một yêu cầu có bị rải ra nhiều thành phần không? | Có những thay đổi liên mô-đun hợp lệ, chẳng hạn đổi giao thức |
| Thời gian sửa/review, lỗi hồi quy, độ ổn định test | Chi phí thay đổi có thể hiện ra trong quy trình không? | Bị ảnh hưởng bởi năng lực nhóm, quy mô yêu cầu, hạ tầng và quy trình |
| Test coverage và độ mạnh của assertion | Có lưới an toàn cho refactoring không? | Coverage không chứng minh test phát hiện sai hành vi |

Hãy dùng xu hướng và các trường hợp cụ thể thay cho một con số chụp tại một thời điểm. Chẳng hạn, đọc hai hoặc ba PR gần đây liên quan đến một quy tắc thường hữu ích hơn chỉ nhìn thấy cảnh báo "method too long".

## 6. Khi nào nên "trả" nợ kỹ thuật?

Không cần xử lý mọi code smell ngay khi phát hiện. Mức ưu tiên phụ thuộc vào **khả năng tiếp tục trả lãi**, **hậu quả khi thay đổi thất bại**, **giá trị của cải thiện** và **chi phí/rủi ro thực hiện**.

Có thể đánh giá theo bốn câu hỏi:

1. **Sắp thay đổi ở đây bao nhiêu lần?** Thành phần thường xuyên nhận yêu cầu mới có khả năng phát sinh thêm chi phí lớn hơn.
2. **Mỗi lần thay đổi đang tốn thêm điều gì?** Tìm nhiều vị trí, viết thêm test trùng lặp, thời gian review dài, hoặc nguy cơ sửa thiếu?
3. **Sai sót nghiêm trọng tới mức nào?** Lỗi hiển thị ít quan trọng khác với lỗi tính tiền, mất dữ liệu hoặc vi phạm bất biến nghiệp vụ.
4. **Có thể cải thiện an toàn không?** Có test đáng tin cậy, phạm vi sửa nhỏ, ranh giới trách nhiệm rõ và cách triển khai từng bước không?

Một phép ước lượng *minh họa* có thể làm rõ quyết định: giả sử mỗi lần thay đổi quy tắc hiện tốn thêm 2 giờ để đồng bộ các bản sao; sau refactor còn 0,5 giờ; chi phí refactor và kiểm thử ban đầu là 4 giờ. Mức tiết kiệm ước tính là **1,5 giờ mỗi lần thay đổi**, nên khoảng **ba lần thay đổi tương lai** mới bù được 4 giờ ban đầu (chưa tính rủi ro triển khai và lợi ích giảm lỗi). Đây là mô hình suy nghĩ, không phải định luật; nếu không dự kiến có lần thay đổi nào, lợi ích tiết kiệm thời gian có thể không xuất hiện.

Về thực hành, có thể ưu tiên:

- **Xử lý cùng thay đổi liên quan:** sắp sửa chức năng và smell đang trực tiếp cản việc sửa; thêm test, refactor một bước nhỏ rồi thực hiện yêu cầu.
- **Lập công việc kỹ thuật riêng:** có bằng chứng về chi phí lặp lại, rủi ro lớn hoặc nhiều luồng cùng bị ảnh hưởng; cần thảo luận phạm vi và điều kiện hoàn thành.
- **Theo dõi có chủ đích:** code smell hiện rõ nhưng ít thay đổi, tác động thấp hoặc cách sửa còn chưa chắc đúng; ghi lại giả thuyết và điều kiện cần đánh giá lại.

Không nên dùng số lượng code smell còn lại như chỉ tiêu tối ưu duy nhất. Một chiến dịch "xóa hết cảnh báo" dễ tạo abstraction thừa, thay đổi mã ổn định không cần thiết và làm phân tán sự chú ý khỏi rủi ro có thật.

## 7. Quy trình refactoring có kiểm chứng

**Bước 1 — Mô tả vấn đề bằng một ví dụ thay đổi.** Thay cho "class này xấu", hãy ghi: "Đổi chính sách VIP phải sửa cả checkout và invoice; PR trước đã bỏ sót invoice". Nêu rõ hành vi cần giữ nguyên.

**Bước 2 — Xác nhận trách nhiệm và ranh giới nghiệp vụ.** Hỏi các đoạn mã có cùng lý do thay đổi không; xem test, người hiểu miền nghiệp vụ và lịch sử quyết định. Không gộp những khái niệm chỉ tình cờ giống nhau.

**Bước 3 — Tạo lưới an toàn.** Chạy test hiện có, bổ sung test cho hành vi quan trọng và các trường hợp biên. Nếu hệ thống cũ thiếu test, bắt đầu bằng characterization tests để ghi nhận hành vi đang tồn tại; cần phân biệt hành vi hiện tại với hành vi đúng theo yêu cầu.

**Bước 4 — Chọn kỹ thuật nhỏ nhất xử lý nguyên nhân.** Chẳng hạn, dùng Extract Method/Extract Function cho khối có trách nhiệm rõ; Extract Class khi các trách nhiệm có lý do thay đổi độc lập; Move Method khi hành vi thuộc về dữ liệu của một đối tượng khác; gom quy tắc trùng lặp *sau khi* xác nhận chúng thực sự có chung ý nghĩa. Với Shotgun Surgery, tìm lại ranh giới trách nhiệm để một lý do thay đổi nằm ở vị trí phù hợp.

**Bước 5 — Giữ nguyên hành vi, kiểm thử và review theo từng bước.** So sánh đầu ra và tác dụng phụ, chạy test tự động lẫn kiểm thử tích hợp cần thiết. Đặc biệt kiểm tra API, dữ liệu lưu trữ, thứ tự gọi, ngoại lệ và hành vi đồng thời nếu chúng liên quan.

**Bước 6 — Quan sát kết quả.** Lần thay đổi sau có cần ít điểm sửa hơn, dễ review hơn, ít lỗi hơn không? Nếu không, xem lại giả thuyết về nguyên nhân nợ kỹ thuật thay vì kết luận rằng "code đã đẹp" là đủ.

Có thể lưu một ghi nhận ngắn để nhóm cùng hiểu:

> **Dấu hiệu:** Duplicate Code trong hai luồng tính tiền.  
> **Bằng chứng:** Hai PR thay đổi cùng quy tắc ở hai nơi; một lần xảy ra sai lệch hóa đơn.  
> **Rủi ro:** Chênh lệch số tiền hiển thị và số tiền tính tại checkout khi đổi chính sách.  
> **Giải pháp đề xuất:** Đưa phép tính vào thành phần sở hữu quy tắc giá, giữ ngữ nghĩa lịch sử giao dịch, bổ sung test cho cả hai luồng.  
> **Điều kiện hoàn thành:** Test cũ và mới đạt; thay đổi quy tắc hiện hành chỉ cần sửa một nơi; hóa đơn cũ vẫn hiển thị đúng.

## 8. Những ngộ nhận thường gặp

**"Có code smell tức là code đang sai."** Không hẳn. Smell là tín hiệu để khảo sát thiết kế, còn lỗi là hành vi sai so với yêu cầu. Một smell có thể tồn tại lâu mà không gây sự cố; một lỗi nghiêm trọng cũng có thể nằm trong mã rất gọn.

**"Mọi code smell đều là nợ kỹ thuật cần trả ngay."** Chỉ nên ưu tiên khi có giả thuyết thuyết phục về chi phí hoặc rủi ro. Refactoring cũng có chi phí cơ hội và có thể tạo hồi quy nếu thiếu lưới an toàn.

**"Làm cho code ngắn đi là tăng chất lượng."** Giảm số dòng không tự động tăng độ dễ hiểu hay giảm phụ thuộc. Chất lượng đến từ ranh giới trách nhiệm phù hợp, khả năng kiểm chứng và chi phí thay đổi thực tế.

**"Tỷ lệ coverage cao chứng minh có thể refactor an toàn."** Coverage chỉ cho biết phần mã nào được thực thi khi chạy test; assertion yếu hoặc test thiếu ca biên vẫn có thể bỏ sót lỗi. Cần quan sát cả chất lượng test và hành vi tích hợp.

**"Đã refactor thì phải nhân tiện thay đổi quy tắc."** Trộn thay đổi cấu trúc và thay đổi nghiệp vụ khiến khó xác định nguyên nhân khi có lỗi. Tách các bước giúp review và kiểm chứng rõ ràng.

## 9. Tự kiểm tra cách suy luận

Xét hai tình huống sau:

- **Tình huống A:** một phương thức 120 dòng xử lý định dạng dữ liệu cũ; có test đầy đủ, gần như không đổi trong ba năm và không nằm trên đường chạy quan trọng.
- **Tình huống B:** ba hàm 15 dòng chứa cùng quy tắc hạn mức; tháng nào cũng thay đổi, từng có lỗi vì cập nhật thiếu một hàm.

Nếu chỉ dựa trên độ dài mã, A dễ bị đánh dấu nhiều hơn. Nhưng nếu mục tiêu là giảm chi phí và rủi ro phát triển trong những tháng tới, **B thường đáng ưu tiên điều tra hơn**: có bằng chứng thay đổi thường xuyên và từng xảy ra sai lệch. Điều đó chưa đủ để gộp ba hàm ngay; trước tiên vẫn phải xác nhận chúng thuộc cùng chính sách, xét yêu cầu lưu vết lịch sử và bổ sung test. A có thể được theo dõi đến khi xuất hiện nhu cầu sửa hoặc rủi ro mới.

### Ghi nhớ

**Code smell chỉ ra nơi cần đặt câu hỏi. Nợ kỹ thuật cho biết tại sao trở ngại đó có thể khiến tương lai đắt đỏ hơn. Chất lượng nội tại mô tả khả năng cấu trúc hỗ trợ thay đổi an toàn và bền vững.** Để đi từ nhận diện đến hành động, luôn gắn dấu hiệu với ngữ cảnh, dữ liệu sửa đổi, test và một kỹ thuật refactoring có mục tiêu cụ thể.
