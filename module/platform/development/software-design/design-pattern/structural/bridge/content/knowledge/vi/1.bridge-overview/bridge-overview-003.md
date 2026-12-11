# Vấn đề bùng nổ lớp con khi kết hợp nhiều chiều thay đổi bằng kế thừa

## Vì sao kế thừa có thể làm số lớp tăng nhanh?

Kế thừa hữu ích khi ta muốn biểu diễn quan hệ *là một loại của* và chia sẻ hành vi giữa các kiểu có cùng bản chất. Tuy nhiên, nếu dùng kế thừa để biểu diễn đồng thời nhiều chiều thay đổi độc lập, số lớp con có thể tăng theo cấp số nhân.

Hãy xét một hệ thống gửi thông báo. Nghiệp vụ có hai chiều thay đổi:

- **Loại thông báo:** thông báo thông thường và thông báo khẩn cấp.
- **Kênh gửi:** email, SMS và thông báo đẩy (push).

Nếu tạo một lớp cho từng tổ hợp, ta sẽ có các lớp như `ThongBaoThuongQuaEmail`, `ThongBaoThuongQuaSMS`, `ThongBaoThuongQuaPush`, `ThongBaoKhanQuaEmail`, `ThongBaoKhanQuaSMS` và `ThongBaoKhanQuaPush`.

| Loại thông báo | Email | SMS | Push |
|---|---|---|---|
| Thông thường | `ThongBaoThuongQuaEmail` | `ThongBaoThuongQuaSMS` | `ThongBaoThuongQuaPush` |
| Khẩn cấp | `ThongBaoKhanQuaEmail` | `ThongBaoKhanQuaSMS` | `ThongBaoKhanQuaPush` |

Với 2 loại thông báo và 3 kênh gửi, cách làm này tạo ra 2 × 3 = 6 lớp cụ thể. Khi thêm loại thông báo hoặc kênh gửi, ta phải cân nhắc tạo thêm lớp cho từng tổ hợp liên quan. Nếu có `m` biến thể ở chiều thứ nhất và `n` biến thể ở chiều thứ hai, số tổ hợp có thể lên tới `m × n`. Với ba hoặc nhiều chiều, số lớp còn tăng nhanh hơn.

Vấn đề không chỉ nằm ở số lượng tệp. Mỗi lớp tổ hợp thường trộn hai trách nhiệm: quy tắc nghiệp vụ của loại thông báo và chi tiết gửi qua một kênh cụ thể. Vì thế:

- Thêm một kênh mới có thể buộc ta sửa hoặc tạo lớp cho mọi loại thông báo.
- Thay đổi cách định dạng thông báo khẩn cấp có thể phải lặp lại ở nhiều lớp gửi khác nhau.
- Một tổ hợp mới có thể sao chép gần như toàn bộ mã từ tổ hợp cũ, rồi chỉ thay một phần nhỏ.
- Người bảo trì phải tìm đúng lớp đại diện cho từng cặp biến thể trước khi sửa hành vi.

Kế thừa đang được dùng để mô tả hai trục biến thể cùng lúc, dù chúng có thể thay đổi độc lập. Đây là dấu hiệu nên xem xét mẫu Bridge.

## Bridge tách hai chiều thay đổi như thế nào?

Bridge tách phần **abstraction** (trừu tượng hóa nghiệp vụ) khỏi phần **implementation** (cách thực hiện công việc), rồi nối chúng bằng composition. Mỗi phía có thể có hệ phân cấp riêng. Abstraction giữ một tham chiếu đến một interface implementor và ủy quyền phần công việc tương ứng cho đối tượng đó.

Trong ví dụ thông báo:

- Phía abstraction mô tả thông báo thông thường, thông báo khẩn cấp và quy tắc xử lý tiêu đề.
- Phía implementation mô tả cách gửi qua email, SMS hoặc push.
- Một đối tượng thông báo chứa một đối tượng kênh gửi. Ta có thể ghép một loại thông báo với bất kỳ kênh nào tương thích với interface.

```mermaid
classDiagram
    class ThongBao {
        -KenhGuiThongBao kenh
        +gui(nguoiNhan, tieuDe, noiDung)
        #tieuDeHienThi(tieuDe)
    }
    class ThongBaoThuong
    class ThongBaoKhanCap
    class KenhGuiThongBao {
        <<interface>>
        +gui(nguoiNhan, tieuDe, noiDung)
    }
    class KenhEmail
    class KenhSMS
    class KenhPush

    ThongBao <|-- ThongBaoThuong
    ThongBao <|-- ThongBaoKhanCap
    KenhGuiThongBao <|.. KenhEmail
    KenhGuiThongBao <|.. KenhSMS
    KenhGuiThongBao <|.. KenhPush
    ThongBao o--> KenhGuiThongBao : ủy quyền
```

Mối quan hệ quan trọng là `ThongBao` **có một** `KenhGuiThongBao`. `ThongBao` không cần biết đối tượng cụ thể là email, SMS hay push; nó chỉ gọi hợp đồng mà interface cung cấp.

| Thành phần Bridge | Vai trò trong ví dụ |
|---|---|
| Abstraction | `ThongBao`: giữ tham chiếu đến kênh gửi và cung cấp thao tác nghiệp vụ chung. |
| Refined Abstraction | `ThongBaoThuong`, `ThongBaoKhanCap`: mở rộng hoặc điều chỉnh quy tắc của loại thông báo. |
| Implementor | `KenhGuiThongBao`: hợp đồng chung cho thao tác gửi. |
| Concrete Implementor | `KenhEmail`, `KenhSMS`, `KenhPush`: hiện thực thao tác gửi theo từng kênh. |

## Ví dụ triển khai bằng Java

Trước tiên, định nghĩa interface cho phía implementation. Interface này diễn tả khả năng gửi thông báo mà không gắn với nhà cung cấp hay giao thức cụ thể.

```java
interface KenhGuiThongBao {
    void gui(String nguoiNhan, String tieuDe, String noiDung);
}

final class KenhEmail implements KenhGuiThongBao {
    @Override
    public void gui(String nguoiNhan, String tieuDe, String noiDung) {
        System.out.printf("[EMAIL] To=%s | %s: %s%n",
                nguoiNhan, tieuDe, noiDung);
    }
}

final class KenhSMS implements KenhGuiThongBao {
    @Override
    public void gui(String nguoiNhan, String tieuDe, String noiDung) {
        System.out.printf("[SMS] To=%s | %s: %s%n",
                nguoiNhan, tieuDe, noiDung);
    }
}

final class KenhPush implements KenhGuiThongBao {
    @Override
    public void gui(String nguoiNhan, String tieuDe, String noiDung) {
        System.out.printf("[PUSH] To=%s | %s: %s%n",
                nguoiNhan, tieuDe, noiDung);
    }
}
```

Tiếp theo, xây dựng abstraction. Lớp này nhận implementor qua constructor và ủy quyền thao tác gửi cho nó. Phương thức `tieuDeHienThi` là điểm mở rộng để các loại thông báo điều chỉnh cách thể hiện tiêu đề.

```java
import java.util.Objects;

abstract class ThongBao {
    private final KenhGuiThongBao kenh;

    protected ThongBao(KenhGuiThongBao kenh) {
        this.kenh = Objects.requireNonNull(kenh, "kenh khong duoc null");
    }

    public final void gui(String nguoiNhan, String tieuDe, String noiDung) {
        kenh.gui(nguoiNhan, tieuDeHienThi(tieuDe), noiDung);
    }

    protected String tieuDeHienThi(String tieuDe) {
        return tieuDe;
    }
}

final class ThongBaoThuong extends ThongBao {
    ThongBaoThuong(KenhGuiThongBao kenh) {
        super(kenh);
    }
}

final class ThongBaoKhanCap extends ThongBao {
    ThongBaoKhanCap(KenhGuiThongBao kenh) {
        super(kenh);
    }

    @Override
    protected String tieuDeHienThi(String tieuDe) {
        return "[KHAN] " + tieuDe;
    }
}
```

Cuối cùng, client kết hợp hai phía. Cùng một `ThongBaoKhanCap` có thể dùng email hoặc SMS; không cần tạo hai lớp riêng cho hai tổ hợp đó.

```java
public class ViDuBridge {
    public static void main(String[] args) {
        ThongBao thongBaoThuong =
                new ThongBaoThuong(new KenhPush());
        ThongBao canhBaoQuaEmail =
                new ThongBaoKhanCap(new KenhEmail());
        ThongBao canhBaoQuaSms =
                new ThongBaoKhanCap(new KenhSMS());

        thongBaoThuong.gui("user-01", "Cap nhat", "He thong da san sang.");
        canhBaoQuaEmail.gui("ops@example.com", "May chu loi", "Can kiem tra ngay.");
        canhBaoQuaSms.gui("0900000000", "Canh bao", "Dich vu dang gian doan.");
    }
}
```

Trong ví dụ này, `ThongBaoKhanCap` chỉ chứa quy tắc dành cho thông báo khẩn cấp. Nó không cần biết cách tạo email hay gửi SMS. Tương tự, các lớp kênh gửi chỉ chịu trách nhiệm thực hiện thao tác gửi theo kênh; chúng không cần biết thông báo là thông thường hay khẩn cấp.

Muốn dùng cách gửi khác, client truyền một implementor khác khi tạo đối tượng, ví dụ thay `new KenhEmail()` bằng `new KenhSMS()`. Vì tham chiếu `kenh` ở ví dụ trên là `final`, việc thay kênh tạo ra một đối tượng thông báo mới. Nếu nghiệp vụ cần đổi kênh trên cùng một đối tượng trong lúc chạy, có thể thiết kế một phương thức thay implementor; khi đó cần xác định rõ quy tắc đồng bộ và thời điểm thay đổi, đặc biệt nếu đối tượng được nhiều luồng dùng chung.

## Bridge giảm số lớp và giảm phụ thuộc ra sao?

Với 2 loại thông báo và 3 kênh gửi, cách tạo lớp cho từng tổ hợp cần 6 lớp cụ thể. Với Bridge, ta có 2 lớp biến thể ở phía abstraction và 3 lớp biến thể ở phía implementation; các đối tượng được ghép khi chạy. Khi thêm `KenhWebhook`, ta bổ sung một implementor mới. Các lớp thông báo hiện có có thể dùng kênh mới ngay nếu hợp đồng `KenhGuiThongBao` đáp ứng nhu cầu.

| Thay đổi | Nếu tạo lớp cho từng tổ hợp | Nếu dùng Bridge |
|---|---|---|
| Thêm kênh gửi | Có thể phải thêm một lớp cho mỗi loại thông báo. | Thêm một lớp implementor mới. |
| Thêm loại thông báo | Có thể phải thêm một lớp cho mỗi kênh gửi. | Thêm một refined abstraction mới. |
| Sửa cách gửi email | Có nguy cơ phải sửa nhiều lớp tổ hợp chứa logic email. | Sửa `KenhEmail` tại một nơi. |
| Sửa quy tắc thông báo khẩn cấp | Có nguy cơ lặp sửa trên từng kênh. | Sửa `ThongBaoKhanCap` tại một nơi. |

Nếu hai phía có lần lượt `m` và `n` biến thể, số lớp cụ thể thường gần `m + n` thay vì phải tạo đủ `m × n` tổ hợp. Đây là cách nhìn về quy mô thiết kế, không phải cam kết rằng mọi hệ thống Bridge luôn có chính xác số lớp đó: các quy tắc đặc biệt của từng tổ hợp vẫn có thể cần xử lý riêng.

Lợi ích chính là hai chiều thay đổi ít phụ thuộc trực tiếp vào nhau. Phía abstraction chỉ phụ thuộc vào interface implementor; phía implementation không cần phụ thuộc ngược vào các lớp thông báo cụ thể. Client hoặc cấu hình ứng dụng quyết định cách ghép hai phía.

## Phân biệt Bridge với Adapter và Strategy

Ba mẫu này có thể cùng xuất hiện dưới dạng composition và interface, nhưng giải quyết các ý định khác nhau.

| Mẫu | Vấn đề chính | Cách sử dụng điển hình |
|---|---|---|
| **Bridge** | Hai chiều biến thể cần phát triển độc lập, nhưng kế thừa đang buộc chúng thành các lớp tổ hợp. | Tách abstraction và implementor thành hai hệ phân cấp; nối chúng bằng một tham chiếu composition. |
| **Adapter** | Một lớp hoặc thư viện có sẵn cung cấp interface không tương thích với interface client mong đợi. | Bọc đối tượng có sẵn và chuyển đổi lời gọi hoặc dữ liệu để hai interface làm việc được với nhau. |
| **Strategy** | Một ngữ cảnh cần chọn hoặc thay thế một thuật toán/hành vi trong cùng một nhóm mục đích. | Đưa từng thuật toán vào một strategy có chung interface rồi ủy quyền cho strategy được chọn. |

Ví dụ, nếu thư viện gửi email hiện có một API không khớp với `KenhGuiThongBao`, ta có thể viết **Adapter** để chuyển API đó sang interface của hệ thống. Adapter xử lý sự không tương thích của một thành phần đã có.

Nếu hệ thống chỉ cần chọn một thuật toán tính phí như `TinhPhiTheoKhoangCach` hoặc `TinhPhiCoDinh`, **Strategy** là cách diễn đạt trực tiếp cho việc thay thuật toán. Strategy tập trung vào một nhóm hành vi có thể thay thế trong một ngữ cảnh.

Trong ví dụ thông báo, **Bridge** là lựa chọn phù hợp khi ta chủ động tách hai chiều độc lập: loại thông báo và kênh gửi. Một implementor của Bridge có thể có hành vi giống Strategy vì abstraction cũng ủy quyền cho một đối tượng được chọn. Điểm phân biệt nằm ở mục tiêu thiết kế: Bridge tổ chức hai hệ phân cấp để chúng phát triển độc lập; Strategy đóng gói các thuật toán có thể thay thế cho một ngữ cảnh. Tên mẫu không được quyết định chỉ bởi việc mã có một interface và một trường tham chiếu.

## Khi nào nên cân nhắc Bridge?

Bridge thường hữu ích khi có các dấu hiệu sau:

- Một abstraction có nhiều biến thể nghiệp vụ và cách thực hiện cũng có nhiều biến thể riêng.
- Hai nhóm biến thể có khả năng được bổ sung hoặc thay đổi độc lập.
- Các lớp hiện tại chủ yếu khác nhau ở tổ hợp giữa hai chiều, dẫn đến nhiều mã lặp.
- Client cần kết hợp nhiều biến thể hợp lệ mà không muốn tạo lớp cho từng cặp.
- Chi tiết triển khai có thể thay đổi theo nền tảng, nhà cung cấp, thiết bị hoặc môi trường chạy.

Không nên thêm Bridge chỉ để có thêm interface và lớp. Nếu chỉ có một abstraction đơn giản, một cách triển khai ổn định và không có dấu hiệu xuất hiện chiều biến thể thứ hai, thiết kế Bridge có thể làm mã khó theo dõi hơn lợi ích mà nó đem lại.

## Các bước refactor từ kế thừa sang Bridge

1. **Liệt kê các chiều thay đổi.** Tách quy tắc nghiệp vụ khỏi chi tiết kỹ thuật. Trong ví dụ, loại thông báo và kênh gửi là hai chiều khác nhau.
2. **Tìm hành vi chung ở phía implementation.** Xác định thao tác mà mọi kênh phải cung cấp, rồi tạo interface như `KenhGuiThongBao`.
3. **Tạo các concrete implementor.** Di chuyển mã gửi email, SMS hoặc push vào từng lớp tương ứng.
4. **Tạo abstraction giữ implementor.** Thay phụ thuộc trực tiếp vào lớp kênh cụ thể bằng tham chiếu đến interface. Abstraction điều phối nghiệp vụ rồi ủy quyền thao tác kỹ thuật.
5. **Giữ biến thể nghiệp vụ ở refined abstraction.** Các lớp con như `ThongBaoKhanCap` chỉ thể hiện khác biệt thuộc loại thông báo.
6. **Ghép hai phía tại nơi khởi tạo.** Client, cấu hình hoặc dependency injection chọn loại thông báo và kênh gửi phù hợp.
7. **Kiểm tra các tổ hợp cần hỗ trợ.** Xác minh mỗi loại thông báo hoạt động với từng kênh tương thích; kiểm tra riêng trường hợp lỗi của từng implementor.

Khi refactor, tránh để `ThongBao` kiểm tra tên lớp cụ thể bằng `if`, `switch` hoặc `instanceof` để quyết định cách gửi. Nếu abstraction phải biết `KenhEmail` hay `KenhSMS`, sự phụ thuộc giữa hai phía đang quay trở lại. Cũng cần tránh tạo lại các lớp như `ThongBaoKhanQuaEmail` chỉ để nối hai phía, trừ khi một tổ hợp thực sự có quy tắc riêng mà hai chiều độc lập không mô tả được.

## Ghi nhớ

Kế thừa trở nên cồng kềnh khi nó phải biểu diễn tích Descartes của nhiều chiều thay đổi độc lập. Bridge giải quyết vấn đề bằng cách tách abstraction và implementation thành hai hệ phân cấp, sau đó kết nối chúng bằng composition và ủy quyền. Nhờ vậy, ta có thể thêm một loại nghiệp vụ hoặc một cách triển khai mà không phải tạo hàng loạt lớp cho mọi tổ hợp. Khi chọn Bridge, hãy chắc rằng hai chiều đó thực sự có lý do để phát triển độc lập và interface ở giữa phản ánh đúng hợp đồng chung.
