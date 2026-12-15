# Xác định điểm kết thúc một phiên làm việc và hành vi tiếp theo

Trong Test-Driven Development (TDD), một danh sách kiểm thử giúp nhóm biến yêu cầu thành những hành vi nhỏ có thể triển khai và xác nhận lần lượt. Khi một kiểm thử vừa chuyển sang xanh, lập trình viên cần quyết định hai việc: hành vi đó đã hoàn tất đủ để dừng phiên làm việc chưa, và nếu tiếp tục thì nên kiểm thử hành vi nào tiếp theo. Quyết định rõ ràng giúp giữ nhịp Red–Green–Refactor, tránh mở rộng phạm vi tùy tiện và để lại trạng thái công việc dễ tiếp tục.

Một phiên làm việc TDD thường tập trung vào một lát cắt chức năng có ý nghĩa, chẳng hạn tính tổng giỏ hàng hoặc áp dụng một mã giảm giá. Phiên làm việc không nhất thiết kết thúc khi toàn bộ danh sách kiểm thử của sản phẩm đã hoàn thành. Nó kết thúc khi phạm vi đã chọn đạt trạng thái ổn định, hoặc khi có lý do rõ ràng để tạm dừng và ghi lại chính xác phần còn dang dở. Danh sách kiểm thử lúc đó cho biết hành vi nào đã được bảo vệ, hành vi nào còn chờ và bước tiếp theo nên là gì.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Tổ chức danh sách kiểm thử thành các hành vi nhỏ, có thể ưu tiên và theo dõi.
- Phân biệt việc hoàn tất một vòng Red–Green–Refactor với việc kết thúc một phiên làm việc.
- Xác định điều kiện để dừng một phiên TDD ở trạng thái ổn định.
- Chọn hành vi tiếp theo dựa trên giá trị, rủi ro, phụ thuộc và thông tin vừa học được.
- Ghi lại trạng thái khi phải dừng giữa chừng để phiên sau có thể tiếp tục an toàn.
- Dùng JUnit và quy trình kiểm thử để xác nhận phần việc đã hoàn thành.

## 1. Phiên làm việc TDD và danh sách kiểm thử

Một **phiên làm việc TDD** là khoảng thời gian có mục tiêu rõ ràng, trong đó nhóm chọn một hoặc một vài hành vi liên quan, viết kiểm thử dẫn dắt việc triển khai, cải thiện thiết kế và xác nhận kết quả. Phạm vi phiên nên đủ nhỏ để có thể hiểu và kiểm soát, nhưng đủ ý nghĩa để tạo ra tiến triển có thể quan sát.

**Danh sách kiểm thử** là tập hợp những hành vi hoặc tình huống mà nhóm muốn phần mềm hỗ trợ. Mỗi mục nên mô tả kết quả mong đợi bằng ngôn ngữ nghiệp vụ hoặc ngôn ngữ của bên sử dụng. Danh sách có thể thay đổi khi nhóm hiểu rõ yêu cầu hơn: thêm trường hợp mới, chia một mục lớn thành các hành vi nhỏ hoặc loại bỏ một mục không còn cần thiết.

Ví dụ, chức năng giỏ hàng có thể bắt đầu với danh sách sau:

| Mã | Hành vi cần kiểm chứng | Ưu tiên ban đầu | Trạng thái |
|---|---|---|---|
| CART-01 | Giỏ hàng mới có tổng tiền bằng 0 | Cao | Chờ |
| CART-02 | Thêm một sản phẩm thì tổng tiền bằng giá sản phẩm nhân số lượng | Cao | Chờ |
| CART-03 | Thêm nhiều sản phẩm thì tổng tiền bằng tổng các dòng hàng | Cao | Chờ |
| CART-04 | Mã giảm giá hợp lệ làm giảm tổng tiền theo quy tắc | Cao | Chờ |
| CART-05 | Mã giảm giá hết hạn bị từ chối | Trung bình | Chờ |
| CART-06 | Đơn đạt ngưỡng được miễn phí giao hàng | Trung bình | Chờ |

Danh sách này giúp cả nhóm nhìn thấy phạm vi và thứ tự dự kiến. Nó không phải một kế hoạch bất biến: nếu khi triển khai CART-02 phát hiện quy tắc làm tròn tiền chưa được xác định, nhóm có thể bổ sung câu hỏi hoặc ví dụ kiểm thử liên quan trước khi tiếp tục.

### Mỗi mục cần mô tả hành vi, không chỉ tên kỹ thuật

Một mục như “thêm phương thức `calculateTotal()`” mô tả công việc triển khai. Một mục như “khi giỏ có hai sản phẩm, tổng tiền bằng tổng giá trị của hai dòng hàng” mô tả hành vi mà bên sử dụng có thể quan sát. Danh sách theo hành vi giúp nhóm thay đổi cấu trúc mã mà vẫn giữ mục tiêu kiểm thử.

Mục quá lớn cũng khó điều khiển. “Hoàn thành checkout” có thể bao gồm xác thực giỏ hàng, áp dụng giảm giá, tính thuế, giao hàng, thanh toán và lưu đơn. Hãy phân rã nó thành những kết quả có thể xác nhận riêng, sau đó xác định thứ tự dựa trên phụ thuộc và rủi ro.

## 2. Phân biệt ba điểm kết thúc

Trong quá trình TDD, có ba mốc thường bị nhầm lẫn:

1. **Kết thúc một vòng Red–Green–Refactor:** một kiểm thử mới đã được chạy đỏ vì hành vi chưa có, mã tối thiểu được viết để chuyển xanh, sau đó thiết kế được cải thiện và kiểm thử liên quan vẫn xanh.
2. **Kết thúc một lát cắt hành vi:** một nhóm kiểm thử đủ để mô tả và bảo vệ một quy tắc nghiệp vụ đã hoàn thành. Ví dụ, tổng tiền giỏ hàng hoạt động với giỏ rỗng, một dòng và nhiều dòng.
3. **Kết thúc một phiên làm việc:** phạm vi đã chọn đạt điểm dừng ổn định, hoặc phiên phải tạm dừng vì thời gian, phụ thuộc hay thông tin còn thiếu. Trạng thái và bước tiếp theo được ghi lại để tiếp tục.

Một phiên có thể chứa nhiều vòng TDD. Ngược lại, một phiên cũng có thể kết thúc sau một vòng nếu lát cắt đã hoàn chỉnh và không còn việc cần làm trong phạm vi đó. Không cần hoàn thành toàn bộ backlog mới được kết thúc phiên.

## 3. Chuẩn bị điểm bắt đầu cho phiên làm việc

Trước khi viết test đầu tiên, hãy xác định mục tiêu và điều kiện làm việc:

- **Mục tiêu phiên:** hành vi hoặc lát cắt nào sẽ được hoàn thành?
- **Phạm vi:** mục nào trong danh sách kiểm thử thuộc phiên này?
- **Điều kiện chấp nhận:** bằng chứng nào cho thấy hành vi đã đúng?
- **Phụ thuộc:** có cần API, cơ sở dữ liệu, dữ liệu mẫu hoặc quyết định nghiệp vụ nào không?
- **Cách chạy test:** lệnh JUnit hoặc lệnh build nào cho phản hồi nhanh nhất?
- **Điểm dừng dự kiến:** khi nào có thể xem lát cắt là ổn định?

Ví dụ, mục tiêu phiên có thể là “hoàn thành cách tính tổng tiền giỏ hàng trước khi áp dụng giảm giá”. Phạm vi gồm CART-01, CART-02 và CART-03. Mã giảm giá và phí giao hàng được giữ trong danh sách chờ vì chúng là quy tắc khác. Nhờ vậy, phiên có ranh giới rõ và tránh đưa thêm nhiều chính sách vào cùng một lần thay đổi.

Nếu yêu cầu còn mơ hồ, hãy ghi câu hỏi cần xác nhận thay vì biến giả định thành tiêu chí kiểm thử. Nếu phụ thuộc bên ngoài chưa sẵn sàng, cân nhắc chọn một hành vi khác không bị chặn, miễn là việc đổi thứ tự không làm sai quan hệ nghiệp vụ.

## 4. Chọn hành vi tiếp theo từ danh sách

Sau khi một test đạt và phần mã đã được refactor, hãy xem lại danh sách. Hành vi tiếp theo nên tạo thêm thông tin hoặc giá trị trong khi giữ phạm vi có thể kiểm soát.

### Các tiêu chí lựa chọn

| Tiêu chí | Câu hỏi định hướng | Ví dụ |
|---|---|---|
| Giá trị người dùng | Hành vi nào đem lại kết quả hữu ích tiếp theo? | Tính đúng tổng tiền trước khi thêm ưu đãi |
| Rủi ro | Quy tắc nào có khả năng gây lỗi hoặc thiệt hại lớn nếu sai? | Tính sai tiền, quyền thanh toán hoặc trạng thái đơn |
| Phụ thuộc | Hành vi nào cần được hoàn thành trước để hành vi khác có thể hoạt động? | Cần tổng tiền cơ bản trước khi áp dụng giảm giá theo phần trăm |
| Độ đơn giản | Có ví dụ nhỏ nào giúp làm rõ thiết kế trước? | Giỏ rỗng trước giỏ có nhiều loại ưu đãi |
| Thông tin mới | Kết quả vừa học có làm thay đổi hiểu biết về yêu cầu không? | Phát hiện cần quy định cách làm tròn tiền trước khi viết test thuế |

Không có một thứ tự cố định cho mọi dự án. Một cách thực hành hữu ích là chọn hành vi nhỏ nhất có giá trị, đồng thời làm rõ rủi ro hoặc phụ thuộc quan trọng. Khi một quy tắc cơ bản đã ổn định, các trường hợp biên và luồng lỗi thường là bước tiếp theo hợp lý.

### Thứ tự ví dụ cho giỏ hàng

Sau khi CART-01 đạt, nhóm có thể chọn CART-02 vì nó là hành vi đơn giản tiếp theo và cung cấp cơ sở cho các dòng hàng. Sau CART-02, CART-03 mở rộng quy tắc sang nhiều dòng. Khi các hành vi tổng tiền cơ bản ổn định, nhóm có thể chọn CART-04 để đưa chính sách giảm giá vào.

Một thứ tự khả thi:

1. Giỏ hàng rỗng có tổng tiền bằng 0.
2. Một sản phẩm với số lượng một có tổng tiền bằng giá sản phẩm.
3. Một sản phẩm với số lượng lớn hơn một có tổng tiền đúng.
4. Nhiều dòng hàng được cộng đúng.
5. Số lượng không hợp lệ bị từ chối theo quy tắc.
6. Mã giảm giá hợp lệ được áp dụng.
7. Mã giảm giá hết hạn hoặc không hợp lệ bị từ chối.
8. Ngưỡng miễn phí giao hàng được áp dụng đúng.

Nếu một yêu cầu mới làm thay đổi thứ tự, cập nhật danh sách và ghi lý do. Ví dụ, nếu chính sách giảm giá phụ thuộc vào loại khách hàng, quyền và dữ liệu khách hàng có thể cần được làm rõ trước khi kiểm thử mã giảm giá.

## 5. Dùng vòng Red–Green–Refactor để hoàn thành từng mục

Khi đã chọn hành vi tiếp theo, chỉ viết ví dụ đủ để diễn tả hành vi đó. Sau đó thực hiện vòng TDD:

### Red — xác nhận hành vi chưa được đáp ứng

Ví dụ, khi giỏ hàng rỗng, tổng tiền phải bằng 0:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class CartTest {
    @Test
    void emptyCartHasZeroTotal() {
        Cart cart = new Cart();

        assertEquals(0, cart.totalInCents());
    }
}
```

Chạy test và xác nhận nó được thực thi nhưng thất bại vì hành vi chưa được triển khai. Lỗi biên dịch, lỗi JUnit discovery hoặc lỗi khởi tạo môi trường không phải tín hiệu Red có ý nghĩa cho quy tắc này.

### Green — triển khai phần tối thiểu

```java
public class Cart {
    public long totalInCents() {
        return 0L;
    }
}
```

Đây là triển khai tối thiểu cho hành vi giỏ rỗng. Chạy lại test để xác nhận nó xanh. Khi thêm hành vi mới, triển khai vừa đủ để tất cả kiểm thử liên quan tiếp tục đạt.

### Refactor — làm rõ thiết kế

Nếu mã có cấu trúc thừa, tên chưa rõ hoặc trách nhiệm bị trộn lẫn, hãy cải thiện nó trong khi giữ nguyên kết quả quan sát được. Sau refactor, chạy lại test mới và các test liên quan. Chỉ đánh dấu mục hoàn thành khi bằng chứng kiểm thử đã được xác nhận và không còn thay đổi dang dở trong phạm vi đó.

## 6. Khi nào một mục kiểm thử được xem là hoàn thành?

Một mục trong danh sách không nên được đánh dấu hoàn thành chỉ vì đã viết test hoặc vì test vừa chạy xanh một lần. Hãy xem xét toàn bộ bằng chứng:

- Yêu cầu hoặc quy tắc đã đủ rõ để xác định kết quả mong đợi.
- Kiểm thử thể hiện đúng hành vi quan sát được và có assertion cụ thể.
- Test đã được chạy và đạt trong môi trường dự án.
- Các trường hợp quan trọng thuộc cùng quy tắc, đặc biệt là biên và lỗi, đã được cân nhắc.
- Mã đã được refactor ở mức cần thiết và các kiểm thử liên quan vẫn đạt.
- Không còn lỗi hoặc thay đổi chưa được ghi nhận có thể làm sai kết quả.

Không phải mọi mục đều cần nhiều test. Một hành vi đơn giản có thể chỉ cần một ví dụ. Một quy tắc có nhiều điều kiện có thể cần vài ví dụ đại diện, bảng quyết định hoặc test tham số hóa. Mức độ bao phủ phải phù hợp với rủi ro và hợp đồng, không dựa trên một số lượng test cố định.

Ví dụ, CART-01 có thể hoàn thành sau một test xác nhận giỏ mới có tổng bằng 0. CART-04 có thể cần nhiều test hơn: mã hợp lệ, mã hết hạn, mã không tồn tại, giới hạn mức giảm và trường hợp tổng tiền sau giảm không âm. Mỗi trường hợp nên xuất phát từ chính sách đã được xác nhận.

## 7. Xác định điểm kết thúc phiên làm việc

Phiên làm việc có thể kết thúc khi đạt một trong hai trạng thái: phạm vi đã hoàn tất và ổn định, hoặc có lý do cần tạm dừng nhưng trạng thái dang dở được ghi lại rõ ràng.

### Điểm dừng ổn định

Một phiên có thể kết thúc ở trạng thái ổn định khi:

1. Các hành vi thuộc phạm vi phiên đã được hoàn thành hoặc được chuyển lại thành mục chờ có lý do.
2. Không còn test đỏ ngoài dự kiến trong phạm vi đã chọn.
3. Test mới và các test liên quan đều xanh sau bước refactor.
4. Mã và dữ liệu test ở trạng thái có thể hiểu, không còn thử nghiệm tạm thời bị bỏ quên.
5. Danh sách kiểm thử đã cập nhật trạng thái và thứ tự ưu tiên.
6. Hành vi tiếp theo đã được chọn hoặc có câu hỏi cụ thể cần giải quyết trước khi tiếp tục.
7. Thay đổi đã được lưu tại checkpoint phù hợp theo quy trình của nhóm.

Một phiên không cần hoàn tất mọi mục trong danh sách. Nếu mục tiêu phiên là tổng tiền giỏ hàng, việc CART-01 đến CART-03 đạt và ổn định là điểm dừng hợp lý, trong khi mã giảm giá và giao hàng tiếp tục ở trạng thái chờ.

### Tạm dừng vì bị chặn hoặc hết thời gian

Đôi khi phiên phải dừng khi test đang đỏ, phụ thuộc chưa sẵn sàng hoặc yêu cầu còn chờ xác nhận. Khi đó, không đánh dấu mục đang làm là hoàn thành. Ghi lại:

- Mục kiểm thử đang thực hiện và hành vi mong đợi.
- Test gần nhất đã chạy, kết quả và lệnh dùng để chạy.
- Test đỏ có chủ ý vì thiếu hành vi hay thất bại do lỗi khác.
- File hoặc thành phần đã thay đổi và trạng thái hiện tại của mã.
- Câu hỏi, phụ thuộc hoặc quyết định đang chặn tiến độ.
- Bước đầu tiên cần làm khi tiếp tục.

Nếu có thể, hãy đưa mã về trạng thái xanh trước khi kết thúc. Nếu cần giữ một test đỏ để tiếp tục phiên sau, hãy ghi rõ đó là trạng thái đang làm, không gộp vào thay đổi được xem là hoàn tất và không để người khác hiểu nhầm rằng suite đang xanh.

## 8. Chọn hành vi tiếp theo sau khi kết thúc một lát cắt

Khi một lát cắt hoàn tất, hãy xem lại danh sách theo ba hướng:

- **Mở rộng trường hợp:** hành vi cơ bản đã đúng; tiếp theo kiểm tra số lượng, dữ liệu biên, lỗi hoặc trạng thái thay thế.
- **Hoàn thành quy tắc phụ thuộc:** một hành vi mới trở nên khả thi vì phần nền đã ổn định, ví dụ áp dụng mã giảm giá sau khi tổng tiền cơ bản hoạt động.
- **Xác nhận ranh giới:** khi logic nội bộ ổn định, kiểm tra tích hợp với repository, API hoặc hệ thống ngoài nếu đó là một phần của yêu cầu.

Ví dụ sau khi hoàn thành tổng tiền cơ bản, nhóm có thể chọn mã giảm giá hợp lệ. Nhưng nếu chính sách mã giảm giá chưa quy định cách tính phần trăm trên tổng trước hay sau thuế, bước tiếp theo nên là làm rõ yêu cầu đó. Viết test dựa trên một giả định chưa thống nhất sẽ tạo ra một hợp đồng giả.

### Không chọn test chỉ vì nó dễ viết

Một test đơn giản có thể tạo tiến triển tốt, nhưng thứ tự nên cân nhắc giá trị và rủi ro. Nếu chức năng có nguy cơ tính sai tiền ở ranh giới làm tròn, trường hợp đó có thể quan trọng hơn một nhánh hiển thị ít rủi ro. Nếu một phụ thuộc có thể làm toàn bộ thiết kế thay đổi, hãy tạo một ví dụ nhỏ để kiểm tra giả định sớm.

### Khi nào cần quay lại mục đã hoàn thành?

Danh sách kiểm thử là công cụ sống. Hãy mở lại mục cũ nếu:

- Yêu cầu hoặc chính sách nghiệp vụ thay đổi.
- Một hành vi mới cho thấy giả định trước đó không đúng.
- Một lỗi thực tế tiết lộ trường hợp chưa được kiểm thử.
- Refactor hoặc thay đổi kiến trúc làm thay đổi hợp đồng quan sát được.
- Test hiện tại không còn xác nhận đúng hành vi mà tên hoặc mô tả của nó tuyên bố.

Khi mở lại, ghi lý do và thêm ví dụ mới. Không sửa test chỉ để làm cho mã hiện tại xanh nếu hành vi theo yêu cầu vẫn chưa đúng.

## 9. Ghi lại trạng thái để tiếp tục phiên sau

Một ghi chú bàn giao ngắn giúp người khác hoặc chính bạn tiếp tục mà không phải tái dựng toàn bộ quá trình. Có thể dùng mẫu:

```text
Mục tiêu phiên:
Phạm vi đã hoàn thành:
Các test đã chạy:
Kết quả cuối cùng:
Mục đang làm dở (nếu có):
Phụ thuộc hoặc câu hỏi còn mở:
Hành vi tiếp theo được chọn:
Lý do chọn:
Lệnh chạy test:
Checkpoint/nhánh làm việc:
```

Ví dụ:

```text
Mục tiêu phiên: Hoàn thành tổng tiền giỏ hàng cơ bản.
Phạm vi đã hoàn thành: CART-01, CART-02, CART-03.
Các test đã chạy: CartTest, CartTotalTest.
Kết quả cuối cùng: Tất cả test liên quan đều xanh sau refactor.
Mục đang làm dở: Không.
Phụ thuộc hoặc câu hỏi còn mở: Chưa có.
Hành vi tiếp theo được chọn: CART-04 - mã giảm giá hợp lệ.
Lý do chọn: Tổng tiền cơ bản đã ổn định và là đầu vào của quy tắc giảm giá.
Lệnh chạy test: ./gradlew test --tests '*Cart*Test'
Checkpoint/nhánh làm việc: cart-total-baseline.
```

Lệnh trong ví dụ chỉ minh họa; hãy dùng lệnh thực tế của dự án. Ghi rõ test đã chạy ở phạm vi nào để người tiếp tục không nhầm việc một lớp test xanh với toàn bộ suite xanh.

## 10. Các sai lầm khi quyết định điểm dừng và hành vi tiếp theo

- **Dừng ngay khi test đầu tiên xanh:** có thể bỏ qua trường hợp biên, test liên quan và refactor. Hãy đánh giá toàn bộ lát cắt đã chọn.
- **Cố hoàn thành toàn bộ danh sách trong một phiên:** làm phạm vi quá lớn và khó giữ phản hồi nhanh. Chọn một mục tiêu phiên có ranh giới rõ.
- **Đánh dấu hoàn thành khi chưa có assertion:** test chỉ chạy mà không kiểm tra kết quả không bảo vệ được hành vi.
- **Để lại test đỏ mà không ghi chú:** người tiếp tục không biết lỗi là có chủ ý hay là hồi quy.
- **Chọn hành vi tiếp theo theo cấu trúc mã:** danh sách nên ưu tiên giá trị nghiệp vụ và rủi ro thay vì tên lớp hoặc phương thức còn thiếu.
- **Không cập nhật danh sách sau khi học được điều mới:** các mục cũ có thể đã sai thứ tự hoặc thiếu tình huống.
- **Bỏ qua refactor vì sắp hết giờ:** mã khó hiểu làm phiên sau tốn thời gian và tăng rủi ro. Nếu chưa thể refactor, ghi rõ phần nợ kỹ thuật và lý do.
- **Cho rằng suite xanh một lần là đủ:** cần biết lệnh nào đã chạy, test nào được thực thi và điều kiện môi trường nào được dùng.

## 11. Checklist kết thúc một phiên TDD

Trước khi dừng, hãy tự kiểm tra:

- [ ] Mục tiêu và phạm vi của phiên đã được xác định rõ.
- [ ] Các mục đã hoàn thành có test tự xác định kết quả.
- [ ] Test mới đã chạy đỏ có ý nghĩa trước khi triển khai, khi áp dụng quy trình TDD.
- [ ] Mã tối thiểu đã chuyển test sang xanh.
- [ ] Đã refactor và chạy lại các test liên quan.
- [ ] Không còn test đỏ ngoài dự kiến trong phạm vi đã tuyên bố hoàn thành.
- [ ] Danh sách đã cập nhật trạng thái, mục chờ và thứ tự ưu tiên.
- [ ] Hành vi tiếp theo hoặc câu hỏi cần giải quyết đã được ghi rõ.
- [ ] Nếu còn việc dang dở, trạng thái hiện tại và cách tái hiện đã được ghi lại.
- [ ] Thay đổi đã được lưu ở checkpoint phù hợp với quy trình nhóm.

Điểm kết thúc tốt của một phiên TDD là trạng thái mà nhóm có thể giải thích điều gì đã được xác nhận, điều gì còn chờ và vì sao hành vi tiếp theo được chọn. Khi danh sách kiểm thử được cập nhật sau mỗi vòng, phiên làm việc có thể dừng ở một lát cắt ổn định mà vẫn giữ được hướng đi rõ ràng cho lần tiếp theo. Điều đó giúp TDD duy trì phản hồi nhanh, bảo vệ hành vi và hỗ trợ thay đổi mã an toàn qua nhiều phiên phát triển.
