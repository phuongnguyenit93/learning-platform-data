# Tránh tạo lớp trừu tượng quá sớm hoặc tái cấu trúc vượt nhu cầu

Trong Test-Driven Development (TDD), sau khi test chuyển xanh, bước Refactor giúp cải thiện cấu trúc mà vẫn giữ nguyên hành vi quan sát được. Tuy nhiên, refactor không có nghĩa là phải tạo thêm interface, framework nội bộ, tầng trung gian hoặc cơ chế mở rộng cho mọi khả năng có thể xuất hiện trong tương lai. Một thiết kế có quá nhiều lớp trừu tượng so với nhu cầu hiện tại cũng làm phần mềm khó hiểu, khó thay đổi và khó kiểm thử.

**Trừu tượng hóa quá sớm** xảy ra khi nhóm tạo một khái niệm tổng quát trước khi có đủ bằng chứng rằng nhiều trường hợp thực sự chia sẻ cùng một quy tắc hoặc cần cùng một điểm mở rộng. **Tái cấu trúc vượt nhu cầu** xảy ra khi thay đổi cấu trúc rộng hơn mục tiêu cần thiết, chẳng hạn chuyển nhiều lớp, thêm tầng kiến trúc hoặc tổng quát hóa một đoạn mã chỉ để chuẩn bị cho yêu cầu chưa được xác nhận.

Thiết kế tốt không phải là thiết kế có nhiều abstraction nhất. Đó là thiết kế thể hiện đúng khái niệm miền, giảm chi phí thay đổi hiện tại và vẫn cho phép tiến hóa khi có nhu cầu thực. Trong TDD, hãy để test và những thay đổi thực tế cung cấp bằng chứng cho abstraction, rồi tạo nó từng bước trong các refactor nhỏ.

## 1. Trừu tượng hóa quá sớm gây ra vấn đề gì?

Một lớp trừu tượng có ích khi nó gom được một khái niệm ổn định hoặc che giấu một chi tiết thay đổi. Nhưng mỗi abstraction cũng tạo ra chi phí: người đọc phải hiểu thêm tên gọi, hợp đồng, luồng gọi và cách các lớp kết hợp với nhau.

Các chi phí thường gặp:

- **Thêm indirection:** muốn hiểu một hành vi đơn giản phải lần theo interface, factory, strategy, registry và nhiều implementation.
- **Tạo khái niệm sai:** hai đoạn mã giống nhau về cú pháp nhưng khác ý nghĩa nghiệp vụ bị ép vào cùng một abstraction.
- **Làm API khó dùng:** abstraction có nhiều tham số, cờ boolean hoặc cấu hình tùy chọn để hỗ trợ những trường hợp chưa tồn tại.
- **Tăng chi phí thay đổi:** một thay đổi nhỏ cần sửa nhiều lớp, đăng ký implementation hoặc cập nhật cấu hình.
- **Khó kiểm thử hơn:** test phải dựng framework nội bộ, mock nhiều tầng hoặc hiểu thứ tự xử lý của một pipeline tổng quát.
- **Khóa chặt thiết kế sai:** khi yêu cầu thật xuất hiện, abstraction ban đầu không phù hợp và phải phá bỏ hoặc thêm nhiều ngoại lệ.
- **Che giấu quy tắc miền:** tên chung như `Processor`, `Manager`, `Handler` hoặc `Engine` không nói rõ chính sách nghiệp vụ nào đang được thực hiện.

Một abstraction sai có thể đắt hơn một ít mã lặp lại. Nếu hai đoạn mã chỉ giống nhau tình cờ, giữ chúng riêng có thể giúp mỗi đoạn tiến hóa theo đúng quy tắc của nó.

## 2. Phân biệt trùng lặp có thể chấp nhận và trùng lặp nguy hiểm

Không phải mọi đoạn mã giống nhau đều cần được hợp nhất. Trước khi trích xuất, hãy hỏi vì sao chúng giống nhau và chúng sẽ thay đổi cùng nhau hay không.

| Loại trùng lặp | Đặc điểm | Cách xử lý thường phù hợp |
|---|---|---|
| Trùng lặp cú pháp | Cùng vài dòng lệnh nhưng giải quyết các quy tắc khác nhau | Có thể giữ riêng; chỉ chia sẻ phần thuật toán thực sự giống nhau |
| Trùng lặp quy tắc | Cùng một chính sách nghiệp vụ được triển khai ở nhiều nơi | Nên tìm một nguồn sự thật chung để tránh lệch hành vi |
| Trùng lặp dữ liệu nền | Nhiều test hoặc thành phần lặp lại cách tạo dữ liệu mặc định | Có thể tạo factory/helper nhỏ nếu tên và trách nhiệm rõ |
| Trùng lặp do chưa biết yêu cầu | Hai trường hợp hiện giống nhau nhưng chưa rõ tương lai có cùng thay đổi không | Giữ cụ thể cho đến khi có thêm bằng chứng |
| Trùng lặp do copy-paste lỗi | Một sửa lỗi phải được lặp lại ở nhiều nơi và dễ bị bỏ sót | Trích xuất khái niệm hoặc quy tắc chung đã được xác nhận |

Một câu hỏi hữu ích là: “Nếu quy tắc này thay đổi, các đoạn mã này có cần thay đổi cùng nhau vì cùng một lý do không?” Nếu câu trả lời là có, abstraction có thể giúp. Nếu chúng thay đổi vì những lý do khác nhau, hợp nhất chúng có thể tạo coupling không cần thiết.

## 3. Đừng tổng quát hóa chỉ vì hai trường hợp đầu tiên giống nhau

Giả sử ứng dụng có hai chính sách giảm giá:

- Thành viên được giảm 5% khi đơn hàng đạt ngưỡng tối thiểu.
- Mã khuyến mại hợp lệ được giảm 5% mà không phụ thuộc hạng thành viên.

Hai đoạn mã có thể cùng chứa phép nhân phần trăm, nhưng điều kiện áp dụng khác nhau:

```java
final class DiscountPolicy {
    long memberDiscount(long subtotal, boolean member) {
        if (!member || subtotal < 300_000) {
            return 0;
        }
        return subtotal * 5 / 100;
    }

    long couponDiscount(long subtotal, boolean couponValid) {
        if (!couponValid) {
            return 0;
        }
        return subtotal * 5 / 100;
    }
}
```

Một thiết kế quá sớm có thể tạo ra một engine tổng quát với nhiều loại điều kiện:

```java
import java.util.List;

interface DiscountRule<C> {
    boolean applies(C context);
    long calculate(C context);
}

final class DiscountEngine<C> {
    private final List<DiscountRule<C>> rules;

    DiscountEngine(List<DiscountRule<C>> rules) {
        this.rules = List.copyOf(rules);
    }

    long calculate(C context) {
        return rules.stream()
                .filter(rule -> rule.applies(context))
                .mapToLong(rule -> rule.calculate(context))
                .sum();
    }
}
```

Engine này có thể hữu ích nếu sản phẩm thực sự có một danh sách quy tắc giảm giá được cấu hình, kết hợp, ưu tiên và thay đổi độc lập. Nhưng với hai chính sách cố định, nó buộc nhóm tạo thêm context, implementation, danh sách đăng ký và quy tắc kết hợp mà yêu cầu chưa cần đến. Cú pháp chung không chứng minh rằng hai chính sách có cùng vòng đời hoặc cùng cách kết hợp.

Ở giai đoạn đầu, hai phương thức cụ thể có thể dễ đọc hơn. Nếu sau này có nhiều chính sách với cùng phép tính phần trăm, có thể trích xuất đúng phần toán học mà không cần tạo engine:

```java
private static long percentageOf(long amount, int percentage) {
    return amount * percentage / 100;
}
```

Khi đó, các điều kiện nghiệp vụ vẫn nằm trong phương thức tương ứng; phần tính toán chung được chia sẻ vì nó thực sự có cùng ý nghĩa. Nếu sau này xuất hiện nhu cầu quản lý quy tắc động, có thể thiết kế abstraction mới dựa trên yêu cầu đó.

## 4. Dùng Rule of Three như một tín hiệu, không phải luật cứng

Một heuristic phổ biến là **Rule of Three**: lần đầu viết một hành vi, lần thứ hai quan sát thêm một trường hợp tương tự, và đến lần thứ ba mới cân nhắc trích xuất abstraction. Ý tưởng là chờ đủ ví dụ để nhận ra điểm chung thật sự thay vì dự đoán từ một trường hợp.

Rule of Three không phải yêu cầu phải copy-paste ba lần. Có những khái niệm miền đã rõ ngay từ đầu và nên được mô hình hóa bằng một abstraction có tên tốt. Ngược lại, ba đoạn mã trông giống nhau vẫn có thể thuộc ba chính sách khác nhau và không nên gộp.

Hãy dùng số lần xuất hiện như một lời nhắc để đặt câu hỏi:

- Các trường hợp có cùng ý nghĩa hay chỉ cùng hình dạng?
- Chúng có cùng quy tắc thay đổi không?
- Tham số nào là khác biệt thật sự và có thể diễn đạt rõ bằng kiểu miền?
- Abstraction có làm code gọi dễ hiểu hơn không?
- Có thể viết test cho abstraction mà không cần dựng quá nhiều cấu hình không?

## 5. Dấu hiệu abstraction có thể đã đến lúc xuất hiện

Một abstraction thường đáng cân nhắc khi có bằng chứng cụ thể như:

- Cùng một quy tắc nghiệp vụ được sao chép và phải sửa ở nhiều nơi mỗi lần yêu cầu thay đổi.
- Nhiều implementation thay thế nhau theo một hợp đồng ổn định, ví dụ adapter thanh toán cho các nhà cung cấp khác nhau.
- Một chi tiết hạ tầng cần được cô lập khỏi logic nghiệp vụ, ví dụ cổng lưu trữ hoặc cổng gửi thông báo.
- Nhiều consumer cần cùng một khái niệm miền và abstraction giúp thống nhất cách sử dụng.
- Test khó kiểm tra một hành vi vì phụ thuộc bên ngoài chưa có ranh giới rõ ràng.
- Một đoạn mã dài đang thực hiện nhiều trách nhiệm có thể đặt tên thành các khái niệm độc lập.

Khi abstraction xuất hiện, tên của nó nên diễn đạt vai trò hoặc chính sách trong miền. `ShippingEligibilityPolicy` cho biết điều gì được quyết định; `PaymentPort` cho biết khả năng mà ứng dụng cần. Những tên chung như `BaseProcessor` hoặc `CommonManager` thường không giúp người đọc hiểu mục đích.

## 6. Dấu hiệu đang trừu tượng hóa quá mức

| Dấu hiệu | Vì sao đáng xem xét | Câu hỏi để điều chỉnh |
|---|---|---|
| Interface chỉ có một implementation và không có ranh giới thay thế có ý nghĩa | Có thể chỉ thêm một tầng chuyển tiếp | Interface có biểu diễn hợp đồng mà consumer cần hay chỉ phản chiếu lớp cụ thể? |
| Nhiều tham số boolean hoặc enum chỉ để chọn hành vi | API đang gom nhiều khái niệm khác nhau | Có nên tách thành các phương thức hoặc kiểu miền rõ nghĩa? |
| Factory/registry chỉ đăng ký một lớp cố định | Cấu hình động có thể chưa cần thiết | Có thể tạo trực tiếp implementation ở composition root không? |
| Base class có nhiều hook rỗng hoặc phương thức ghi đè tùy chọn | Khái niệm cha có thể không ổn định | Các lớp con có thực sự chia sẻ hợp đồng và vòng đời không? |
| Generic framework có nhiều extension point chưa dùng | Đang trả chi phí cho khả năng giả định | Có yêu cầu hiện tại nào cần extension point đó không? |
| Một thao tác đơn giản phải qua nhiều lớp adapter/manager/facade | Indirection làm khó theo dõi luồng | Có lớp nào không thêm chuyển đổi hoặc chính sách hữu ích không? |
| Test cần dựng nhiều mock để gọi một hàm nhỏ | Abstraction có thể làm khó kiểm thử | Có thể giảm phụ thuộc hoặc giữ logic thuần hơn không? |
| Mọi thay đổi nhỏ đều phải sửa nhiều file cấu hình | Abstraction làm tăng chi phí thay đổi | Cấu hình có thực sự cần động hay có thể được cố định ở điểm khởi tạo? |

Một interface có một implementation không tự động là sai. Nó vẫn có thể là cổng kiến trúc quan trọng hoặc ranh giới bảo vệ miền. Ngược lại, có nhiều implementation cũng không chứng minh abstraction tốt nếu chúng không tuân thủ cùng một hợp đồng có ý nghĩa.

## 7. Phân biệt refactor với thiết kế lại quá rộng

Refactor là thay đổi cấu trúc bên trong mà không thay đổi hành vi quan sát được. Một refactor tốt thường có phạm vi nhỏ, có lý do cụ thể và được bảo vệ bởi test. Thiết kế lại (redesign) có thể cần thiết, nhưng nó thường thay đổi ranh giới, mô hình hoặc hành vi và cần được quản lý như một thay đổi có phạm vi riêng.

| Refactor có mục tiêu | Tái cấu trúc vượt nhu cầu |
|---|---|
| Đổi tên biến để thể hiện rõ ý nghĩa | Đổi tên và di chuyển hàng loạt package không liên quan đến mục tiêu |
| Tách một hàm dài thành các hàm có trách nhiệm rõ | Tạo nhiều tầng service/manager chỉ để mỗi lớp có vài dòng |
| Trích xuất quy tắc được dùng lặp lại | Xây framework tổng quát cho một trường hợp hiện tại |
| Thay thế điều kiện phức tạp bằng kiểu miền rõ ràng | Tạo DSL hoặc rule engine khi yêu cầu chưa cần cấu hình động |
| Đưa phụ thuộc ngoài qua một port có ý nghĩa | Tạo interface cho mọi lớp mà không có nhu cầu thay thế hoặc cô lập |
| Giữ test xanh sau mỗi bước nhỏ | Thực hiện thay đổi diện rộng rồi mới chạy test ở cuối |

Nếu một thay đổi bao gồm nhiều mục tiêu như đổi kiến trúc, đổi hành vi, di chuyển package và thay công nghệ cùng lúc, việc tìm nguyên nhân khi test fail sẽ khó hơn. Hãy chia thành các bước có thể review và xác minh độc lập.

## 8. TDD giúp trì hoãn abstraction mà vẫn an toàn

TDD cho phép bắt đầu bằng một hành vi cụ thể. Không cần biết trước thiết kế tổng quát cho tất cả trường hợp. Có thể đi theo quy trình:

1. **Red:** viết test cho một quy tắc cụ thể và quan sát test thất bại.
2. **Green:** triển khai cách đơn giản nhất để đáp ứng test.
3. **Refactor cục bộ:** cải thiện tên, cấu trúc điều kiện và trách nhiệm mà không thêm khả năng chưa cần.
4. **Thêm trường hợp mới:** khi yêu cầu tiếp theo xuất hiện, viết test mới và để nó cho thấy phần nào thực sự giống hoặc khác.
5. **Tìm abstraction sau khi có bằng chứng:** khi nhiều trường hợp cùng một khái niệm lặp lại và phải thay đổi đồng bộ, trích xuất phần chung.
6. **Chạy lại test liên quan và toàn bộ suite phù hợp:** xác nhận abstraction giữ nguyên hành vi của các trường hợp cũ và mới.

Thứ tự này giúp thiết kế phát triển cùng hiểu biết về yêu cầu. Nó không có nghĩa phải chờ đến khi code lặp rất nhiều mới refactor. Nếu một khái niệm miền đã rõ hoặc một ranh giới hạ tầng cần thiết ngay từ đầu, có thể tạo abstraction sớm với lý do cụ thể.

## 9. Ví dụ TDD: từ hai chính sách cụ thể đến phần dùng chung

Giả sử ban đầu chỉ có chính sách giảm giá thành viên. Viết test cho ngưỡng và triển khai trực tiếp:

```java
final class MemberDiscountPolicy {
    long discountFor(long subtotal) {
        if (subtotal < 300_000) {
            return 0;
        }
        return subtotal * 5 / 100;
    }
}
```

Khi yêu cầu thêm mã khuyến mại, viết test riêng cho quy tắc mới. Không nên mặc định mã khuyến mại có cùng điều kiện, thời hạn hoặc cách cộng dồn với ưu đãi thành viên:

```java
final class CouponDiscountPolicy {
    long discountFor(long subtotal, boolean validCoupon) {
        if (!validCoupon) {
            return 0;
        }
        return subtotal * 5 / 100;
    }
}
```

Ở thời điểm này, hai lớp ngắn và diễn đạt hai quy tắc khác nhau. Nếu phép tính phần trăm có quy tắc làm tròn chung và bắt đầu được dùng ở nhiều nơi, có thể trích xuất hàm thuần `percentageOf`. Nếu chính sách tiếp tục khác nhau về giới hạn, thứ tự cộng dồn, ngày hết hạn hoặc nhóm khách hàng, hãy giữ các chính sách riêng.

Khi yêu cầu tiếp theo là quản trị viên có thể cấu hình và sắp xếp thứ tự nhiều quy tắc giảm giá, đó là bằng chứng mới cho một tập hợp `DiscountRule` hoặc pipeline. Thiết kế abstraction khi đó dựa trên hành vi cần có: thứ tự áp dụng, cách kết hợp, điều kiện loại trừ và cách giải thích kết quả. Không cần xây những extension point này trước khi yêu cầu xuất hiện.

## 10. Đừng tạo interface chỉ để mock mọi phụ thuộc

Một lý do thường gặp dẫn đến abstraction thừa là quan niệm mọi lớp đều cần interface để dễ mock. Interface hữu ích khi nó biểu diễn một hợp đồng hoặc ranh giới mà consumer cần. Nhưng với một lớp thuần túy, ổn định và không có phụ thuộc ngoài, có thể dùng trực tiếp lớp thật trong unit test.

Hãy cân nhắc:

- Lớp có phụ thuộc vào hệ thống ngoài, I/O hoặc trạng thái khó kiểm soát không?
- Có nhiều implementation thực sự cần thay thế nhau không?
- Consumer cần một hợp đồng ổn định hay chỉ cần gọi một lớp cụ thể?
- Có thể kiểm tra logic bằng dữ liệu đầu vào và đầu ra mà không mock lớp đó không?
- Interface có tên theo vai trò miền hoặc ranh giới kiến trúc không?

Ví dụ, `PaymentPort` có thể là abstraction hợp lý vì ứng dụng cần giao tiếp với cổng thanh toán và test cần thay thế nhà cung cấp. Một interface `PriceCalculator` chỉ bọc một phép nhân đơn giản với một implementation duy nhất có thể không đem lại giá trị.

## 11. Đánh giá chi phí trước khi thêm abstraction

Trước khi tạo abstraction mới, so sánh hai loại chi phí:

**Chi phí giữ cách cụ thể:** mã lặp lại, sửa ở nhiều nơi, khả năng lệch quy tắc, khó test hoặc khó thay thế phụ thuộc.

**Chi phí của abstraction:** thêm khái niệm, indirection, cấu hình, API tổng quát, test cho cơ chế chung và rủi ro mô hình sai.

Một bảng quyết định nhanh:

| Câu hỏi | Nếu câu trả lời là “có” | Nếu câu trả lời là “không” |
|---|---|---|
| Các đoạn mã biểu diễn cùng một khái niệm nghiệp vụ? | Có thể gom theo khái niệm đó | Giữ riêng hoặc tìm điểm chung hẹp hơn |
| Chúng thường phải thay đổi cùng nhau? | Abstraction có thể giảm chi phí bảo trì | Tránh coupling chỉ vì cú pháp giống nhau |
| Có nhiều implementation cần thay thế theo hợp đồng? | Cổng/interface có thể hữu ích | Chưa cần registry/factory tổng quát |
| Có yêu cầu hiện tại cần mở rộng động? | Thiết kế extension point theo yêu cầu đó | Tránh dự đoán khả năng tương lai |
| Abstraction làm cách gọi đơn giản và rõ hơn? | Tiếp tục xem xét | Giữ cách cụ thể nếu abstraction làm code khó đọc hơn |
| Test abstraction có thể viết với ít setup và assertion rõ? | Có bằng chứng thiết kế có thể kiểm tra | Xem lại trách nhiệm và độ phức tạp |

Không cần tính điểm máy móc. Bảng này giúp nhóm nói rõ lý do trước khi thêm một tầng mới.

## 12. Refactor từng bước và giữ khả năng quay lại

Khi đã quyết định abstraction có giá trị, hãy tạo nó bằng các bước nhỏ:

1. Chạy test hiện có và xác nhận baseline xanh.
2. Trích xuất một phần nhỏ có tên phản ánh đúng ý nghĩa.
3. Chạy test liên quan để xác nhận hành vi không đổi.
4. Thay một consumer tại một thời điểm.
5. Nếu có nhiều implementation, viết contract test cho hợp đồng chung.
6. Xóa mã cũ chỉ khi mọi consumer đã chuyển và test bảo vệ hành vi.
7. Review xem abstraction có ít khái niệm hơn, hoặc ít nhất giảm chi phí thay đổi so với trước không.

Nếu abstraction mới tạo ra nhiều ngoại lệ hoặc tham số tùy chọn, hãy dừng và xem lại mô hình. Có thể cần hai abstraction nhỏ thay vì một abstraction tổng quát, hoặc giữ một phần mã cụ thể.

## 13. Những anti-pattern cần tránh

| Anti-pattern | Hệ quả | Cách điều chỉnh |
|---|---|---|
| YAGNI bị bỏ qua: thêm khả năng “có thể cần sau này” | Phải bảo trì code chưa phục vụ yêu cầu | Chỉ triển khai khả năng có nhu cầu được xác nhận |
| Tạo generic framework cho hai trường hợp đơn giản | Nhiều lớp, cấu hình và indirection | Giữ logic cụ thể; chờ thêm bằng chứng trước khi tổng quát hóa |
| Gộp hai đoạn mã chỉ vì cùng vài dòng | Quy tắc khác nhau bị coupling | Chia sẻ thuật toán hẹp, giữ chính sách riêng |
| Interface cho mọi lớp | Tăng số file mà không tạo ranh giới có ý nghĩa | Tạo interface tại boundary hoặc khi có hợp đồng thay thế |
| Base class với nhiều hook tùy chọn | Khó hiểu lifecycle và hành vi lớp con | Ưu tiên composition hoặc các kiểu cụ thể có trách nhiệm rõ |
| Refactor diện rộng trong cùng commit sửa lỗi | Khó xác định thay đổi nào gây lỗi | Chia refactor và thay đổi hành vi thành bước riêng khi có thể |
| Viết lại test để phù hợp abstraction mới mà không kiểm tra hành vi | Test có thể xác nhận cấu trúc mới thay vì yêu cầu | Giữ assertion theo hành vi quan sát được |
| Tối ưu hóa hiệu năng trước khi đo | Tăng phức tạp mà không có lợi ích thực | Đo bottleneck và đặt mục tiêu trước khi tối ưu |

## 14. Checklist review abstraction và refactor

Trước khi merge một refactor lớn hoặc abstraction mới, hãy hỏi:

1. Vấn đề hiện tại cụ thể là gì: trùng quy tắc, coupling, khó kiểm thử hay khó thay thế phụ thuộc?
2. Abstraction có tên theo khái niệm miền hoặc hợp đồng rõ ràng không?
3. Các trường hợp được gom có cùng lý do thay đổi không?
4. Có yêu cầu hiện tại chứng minh cần extension point hoặc cấu hình động không?
5. Số lớp và indirection mới có làm cách gọi dễ hiểu hơn không?
6. Có thể giữ một phần trùng lặp nhỏ để tránh ghép hai chính sách khác nhau không?
7. Test hiện tại có bảo vệ hành vi trước và sau refactor không?
8. Có thể thực hiện thay đổi thành nhiều bước nhỏ, mỗi bước đều chạy test được không?
9. Abstraction có tham số, boolean hoặc nhánh tùy chọn nào cho thấy nó đang phục vụ quá nhiều trường hợp không?
10. Nếu yêu cầu tương lai khác dự đoán, việc bỏ hoặc thay abstraction này có khó không?

## 15. Kết nối với Red–Green–Refactor

TDD không yêu cầu dự đoán kiến trúc cuối cùng ngay từ test đầu tiên. Test mô tả hành vi cụ thể; triển khai tối thiểu giúp hành vi đó hoạt động; refactor giúp cấu trúc dễ hiểu hơn dựa trên những gì đã học được.

- **Red:** viết test cho yêu cầu hiện tại, không thêm các trường hợp giả định chỉ để chứng minh một framework tổng quát.
- **Green:** triển khai đơn giản nhất đáp ứng test và giữ các quy tắc nghiệp vụ hiển thị.
- **Refactor:** loại bỏ sự phức tạp đã xuất hiện, đặt tên tốt hơn, trích xuất khái niệm có bằng chứng và giữ test xanh sau mỗi bước.
- **Lặp lại:** khi yêu cầu mới xuất hiện, thêm test để thấy điểm chung và khác biệt; chỉ sau đó mới quyết định abstraction cần mở rộng hay thay đổi.

Trừu tượng hóa đúng thời điểm giúp giảm trùng lặp có ý nghĩa và tạo ranh giới ổn định. Trừu tượng hóa quá sớm hoặc tái cấu trúc vượt nhu cầu làm tăng số khái niệm mà nhóm phải hiểu và bảo trì. Hãy bắt đầu cụ thể, học từ các thay đổi thật, và để test bảo vệ từng bước refactor nhỏ.
