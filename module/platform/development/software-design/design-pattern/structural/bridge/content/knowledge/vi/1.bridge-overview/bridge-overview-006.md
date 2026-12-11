# Lợi ích về khả năng mở rộng, thay thế và kiểm thử

Bridge là mẫu thiết kế cấu trúc giúp tách **abstraction** (phần mô tả hành vi ở mức nghiệp vụ) khỏi **implementation** (phần thực hiện hành vi đó). Hai phần liên kết với nhau bằng composition: abstraction giữ một tham chiếu đến interface của implementation và ủy quyền công việc phù hợp cho đối tượng được tiêm vào.

Trong module `SOFTWARE_DESIGN_DESIGN_PATTERN_STRUCTURAL_BRIDGE`, mục tiêu của cách tổ chức này là để hai chiều biến thể có thể phát triển độc lập. Khi loại nghiệp vụ và cách thực thi đều có nhiều lựa chọn, Bridge giúp tránh việc tạo một lớp con cho từng tổ hợp kế thừa, đồng thời làm cho việc thay implementation và kiểm thử abstraction đơn giản hơn.

## Vấn đề: hai chiều biến thể làm số lớp tăng nhanh

Giả sử một hệ thống gửi thông báo có ba loại thông báo: thông thường, khẩn cấp và có xác nhận. Hệ thống cũng cần gửi qua bốn kênh: email, SMS, webhook và ứng dụng di động.

Nếu dùng kế thừa để biểu diễn từng tổ hợp, ta có thể phải tạo các lớp như `ThongBaoThuongQuaEmail`, `ThongBaoThuongQuaSms`, `ThongBaoKhanCapQuaEmail`, `ThongBaoKhanCapQuaSms`... Với (n) loại thông báo và (m) kênh gửi, số lớp kết hợp có thể tiến gần (n \times m). Khi thêm một loại thông báo, ta lại phải xem xét từng kênh; khi thêm một kênh, ta lại phải tạo biến thể cho từng loại thông báo.

Bridge tách hai chiều thành hai hệ phân cấp nhỏ hơn:

- Phía abstraction biểu diễn các loại thông báo và quy tắc nghiệp vụ của chúng.
- Phía implementation biểu diễn các kênh gửi và cách chúng thực hiện thao tác gửi.

Thay vì mã hóa mọi tổ hợp bằng lớp con, client ghép một abstraction với một implementation thông qua composition. Số lớp cốt lõi thường gần (n + m), cộng với các lớp phụ trợ cần thiết. Đây là cách giảm sự phụ thuộc giữa các chiều biến thể, không phải cam kết rằng mọi hệ thống đều có đúng số lớp đó.

## Cấu trúc Bridge

Ví dụ dưới đây dùng các vai trò sau:

| Vai trò | Trách nhiệm trong ví dụ |
|---|---|
| Abstraction | `ThongBao` giữ hành vi chung và tham chiếu đến `KenhGui`. |
| Refined Abstraction | `ThongBaoThuong` và `ThongBaoKhanCap` bổ sung quy tắc cho từng loại thông báo. |
| Implementor | `KenhGui` định nghĩa hợp đồng gửi thông báo. |
| Concrete Implementor | `KenhEmail`, `KenhSms` thực hiện hợp đồng bằng từng kênh cụ thể. |

```mermaid
classDiagram
    direction LR
    class ThongBao {
        -KenhGui kenh
        +gui(nguoiNhan, noiDung)
    }
    class ThongBaoThuong
    class ThongBaoKhanCap
    class KenhGui {
        <<interface>>
        +gui(nguoiNhan, tieuDe, noiDung)
    }
    class KenhEmail
    class KenhSms
    ThongBao <|-- ThongBaoThuong
    ThongBao <|-- ThongBaoKhanCap
    ThongBao o--> KenhGui : composition
    KenhGui <|.. KenhEmail
    KenhGui <|.. KenhSms
```

Điểm quan trọng là `ThongBao` biết hợp đồng `KenhGui`, nhưng không cần biết đang gửi bằng email hay SMS. Ngược lại, `KenhEmail` và `KenhSms` chỉ cần thực hiện hợp đồng; chúng không cần biết quy tắc nào khiến một thông báo trở thành khẩn cấp.

## Ví dụ Java: tách loại thông báo khỏi kênh gửi

Trước tiên, định nghĩa interface ở phía implementation và abstraction giữ một tham chiếu đến interface đó:

```java
import java.util.Objects;

interface KenhGui {
    void gui(String nguoiNhan, String tieuDe, String noiDung);
}

abstract class ThongBao {
    private final KenhGui kenh;

    protected ThongBao(KenhGui kenh) {
        this.kenh = Objects.requireNonNull(kenh);
    }

    public abstract void gui(String nguoiNhan, String noiDung);

    protected final void guiQuaKenh(
            String nguoiNhan, String tieuDe, String noiDung) {
        kenh.gui(nguoiNhan, tieuDe, noiDung);
    }
}
```

`ThongBao` chứa luồng xử lý chung ở mức nghiệp vụ và cung cấp điểm ủy quyền `guiQuaKenh`. Hai loại thông báo có thể áp dụng quy tắc khác nhau mà không phụ thuộc vào kênh gửi:

```java
final class ThongBaoThuong extends ThongBao {
    ThongBaoThuong(KenhGui kenh) {
        super(kenh);
    }

    @Override
    public void gui(String nguoiNhan, String noiDung) {
        guiQuaKenh(nguoiNhan, "Thông báo", noiDung);
    }
}

final class ThongBaoKhanCap extends ThongBao {
    ThongBaoKhanCap(KenhGui kenh) {
        super(kenh);
    }

    @Override
    public void gui(String nguoiNhan, String noiDung) {
        guiQuaKenh(
                nguoiNhan,
                "[KHẨN CẤP] Cần xử lý ngay",
                noiDung + "\nVui lòng ưu tiên xử lý.");
    }
}
```

Các implementation đảm nhiệm chi tiết gửi của từng kênh. Ví dụ rút gọn dùng `System.out` để minh họa; trong ứng dụng thực tế, mỗi lớp có thể gọi SDK hoặc dịch vụ tương ứng:

```java
final class KenhEmail implements KenhGui {
    @Override
    public void gui(String nguoiNhan, String tieuDe, String noiDung) {
        System.out.printf(
                "[EMAIL] To: %s | %s | %s%n",
                nguoiNhan, tieuDe, noiDung);
    }
}

final class KenhSms implements KenhGui {
    @Override
    public void gui(String nguoiNhan, String tieuDe, String noiDung) {
        System.out.printf(
                "[SMS] To: %s | %s: %s%n",
                nguoiNhan, tieuDe, noiDung);
    }
}
```

Client có thể ghép cùng một loại thông báo với các kênh khác nhau:

```java
ThongBao thongBaoEmail = new ThongBaoKhanCap(new KenhEmail());
thongBaoEmail.gui("ops@example.com", "Máy chủ đang gặp sự cố.");

ThongBao thongBaoSms = new ThongBaoKhanCap(new KenhSms());
thongBaoSms.gui("0900000000", "Máy chủ đang gặp sự cố.");
```

Quy tắc đánh dấu khẩn cấp chỉ được viết trong `ThongBaoKhanCap`. Việc gửi qua email hay SMS do implementation được truyền vào quyết định. Nếu cần đổi kênh khi khởi tạo cấu hình, chỉ cần cung cấp implementation khác; abstraction không phải đổi mã. Nếu yêu cầu đổi kênh ngay trên cùng một đối tượng trong lúc chạy, hãy thiết kế thêm API thay kênh một cách tường minh và cân nhắc an toàn luồng khi đối tượng được nhiều luồng dùng chung.

## Lợi ích khi mở rộng

Bridge hữu ích nhất khi hai chiều thay đổi tương đối độc lập. Với ví dụ trên:

| Nhu cầu mới | Phần cần bổ sung | Phần thường không cần sửa |
|---|---|---|
| Thêm loại `ThongBaoCoXacNhan` | Một refined abstraction mới, chứa quy tắc xác nhận. | Các kênh email và SMS hiện có, nếu hợp đồng gửi vẫn đáp ứng yêu cầu. |
| Thêm `KenhWebhook` | Một concrete implementor mới của `KenhGui`. | Các loại thông báo hiện có. |
| Thay nhà cung cấp email | Implementation email hoặc cấu hình tạo implementation. | Quy tắc nghiệp vụ trong `ThongBaoThuong` và `ThongBaoKhanCap`. |

Nhờ đó, thay đổi được khoanh vùng theo đúng chiều biến thể. Nhóm phát triển loại thông báo có thể tập trung vào chính sách nghiệp vụ; nhóm phát triển tích hợp có thể tập trung vào giao tiếp với dịch vụ gửi. Hai phía vẫn cần thống nhất hợp đồng `KenhGui`.

Khả năng mở rộng không có nghĩa là mọi thay đổi đều không chạm đến mã cũ. Nếu thêm yêu cầu mà hợp đồng `KenhGui` chưa biểu đạt được, interface và các implementation liên quan có thể cần được cập nhật. Vì vậy, hãy thiết kế hợp đồng đủ rõ cho trách nhiệm ổn định, tránh đưa chi tiết riêng của một nhà cung cấp vào abstraction chung.

## Lợi ích khi thay thế implementation

Vì abstraction chỉ phụ thuộc vào `KenhGui`, implementation có thể được thay ở nơi lắp ráp đối tượng (composition root), qua cấu hình hoặc factory. Điều này hữu ích khi:

- Chuyển từ nhà cung cấp email này sang nhà cung cấp khác.
- Chọn SMS hoặc webhook theo môi trường triển khai.
- Dùng implementation giả trong môi trường phát triển và kiểm thử.
- Giữ nguyên quy tắc nghiệp vụ trong khi thay đổi thư viện hoặc hạ tầng tích hợp.

Việc thay thế an toàn phụ thuộc vào hợp đồng: mọi `KenhGui` phải tuân thủ cùng ý nghĩa của tham số, lỗi và kết quả gửi. Nếu một implementation âm thầm bỏ qua lỗi hoặc diễn giải tham số khác đi, khả năng thay thế chỉ tồn tại trên hình thức.

## Lợi ích khi kiểm thử

Composition giúp kiểm thử abstraction mà không cần kết nối mạng hoặc khởi tạo dịch vụ email/SMS thật. Trong unit test, truyền một fake implementation để ghi nhận lời gọi và kiểm tra quy tắc nghiệp vụ:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

final class KenhGuiGiaLap implements KenhGui {
    String nguoiNhan;
    String tieuDe;
    String noiDung;

    @Override
    public void gui(String nguoiNhan, String tieuDe, String noiDung) {
        this.nguoiNhan = nguoiNhan;
        this.tieuDe = tieuDe;
        this.noiDung = noiDung;
    }
}

class ThongBaoKhanCapTest {
    @Test
    void themTieuDeVaNoiDungUuTienTruocKhiUyThac() {
        KenhGuiGiaLap kenhGiaLap = new KenhGuiGiaLap();
        ThongBao thongBao = new ThongBaoKhanCap(kenhGiaLap);

        thongBao.gui("ops@example.com", "Máy chủ ngừng phản hồi.");

        assertEquals("ops@example.com", kenhGiaLap.nguoiNhan);
        assertEquals("[KHẨN CẤP] Cần xử lý ngay", kenhGiaLap.tieuDe);
        assertEquals(
                "Máy chủ ngừng phản hồi.\nVui lòng ưu tiên xử lý.",
                kenhGiaLap.noiDung);
    }
}
```

Test trên xác nhận `ThongBaoKhanCap` định dạng thông tin và ủy thác đúng dữ liệu cho hợp đồng. Nó không chứng minh email hoặc SMS thật sự được gửi thành công. Mỗi concrete implementor vẫn cần kiểm thử riêng, chẳng hạn kiểm thử hợp đồng với fake SDK hoặc integration test ở môi trường phù hợp.

Nên chia kiểm thử thành các lớp trách nhiệm:

1. **Unit test abstraction:** dùng fake để kiểm tra quy tắc nghiệp vụ, tiêu đề, nội dung và việc ủy thác.
2. **Unit test implementation:** kiểm tra cách concrete implementor chuyển dữ liệu sang SDK hoặc client của kênh.
3. **Integration test:** xác nhận cấu hình, xác thực và giao tiếp với dịch vụ bên ngoài khi cần.

Cách chia này giúp lỗi được định vị nhanh hơn. Khi unit test của abstraction thất bại, ta có thể tập trung vào quy tắc nghiệp vụ; khi integration test thất bại, ta có thể tập trung vào cấu hình hoặc dịch vụ bên ngoài.

## Phân biệt Bridge với Adapter và Strategy

Ba mẫu này đều có thể sử dụng composition và interface, nhưng giải quyết những vấn đề khác nhau:

| Mẫu | Vấn đề chính | Ý định thiết kế |
|---|---|---|
| **Bridge** | Hai chiều biến thể cần phát triển độc lập. | Tách abstraction khỏi implementation bằng một hợp đồng được thiết kế để hai phía có thể mở rộng riêng. |
| **Adapter** | Client và một lớp/dịch vụ có sẵn không tương thích interface. | Chuyển đổi interface hiện có sang interface mà client mong đợi. |
| **Strategy** | Một đối tượng cần lựa chọn giữa nhiều thuật toán cho cùng một nhiệm vụ. | Đóng gói các thuật toán có thể thay thế và cho phép chọn thuật toán phù hợp. |

Ví dụ, `KenhGui` trong Bridge là một trục triển khai lâu dài của hệ thống thông báo. Nếu đã có một thư viện gửi tin với phương thức `sendMessage(...)` không khớp `KenhGui.gui(...)`, ta có thể đặt một Adapter trước thư viện đó để chuyển đổi lời gọi. Còn nếu hệ thống cần chọn thuật toán tính phí giao hàng nhanh hoặc tiết kiệm cho cùng một đơn hàng, Strategy là lựa chọn trực tiếp hơn.

Ranh giới giữa các mẫu đôi khi phụ thuộc vào mục đích thiết kế. Một cấu trúc dùng interface và composition tự nó chưa đủ để kết luận đó là Bridge; hãy xem hệ thống đang tách hai chiều biến thể, chuyển đổi interface không tương thích hay thay thế một thuật toán.

## Khi nào nên dùng và cần cân nhắc gì?

Nên cân nhắc Bridge khi:

- Có ít nhất hai chiều biến thể có khả năng thay đổi độc lập.
- Nếu dùng kế thừa để biểu diễn mọi tổ hợp, số lớp con sẽ tăng nhanh.
- Muốn thay implementation mà không sửa logic nghiệp vụ.
- Cần kiểm thử abstraction độc lập với hạ tầng bên ngoài.

Bridge làm cấu trúc có thêm interface, đối tượng ủy quyền và một bước gián tiếp. Với một hành vi đơn giản chỉ có một chiều biến thể ổn định, chi phí này có thể lớn hơn lợi ích. Không nên tạo Bridge chỉ vì muốn có thêm interface; hãy dùng nó khi sự độc lập giữa abstraction và implementation giải quyết một áp lực thay đổi thực tế.

Khi áp dụng, hãy xác định rõ hai chiều biến thể, đặt hợp đồng ở ranh giới phù hợp, tiêm implementation qua constructor hoặc factory, rồi kiểm tra rằng mỗi phía có thể phát triển mà không phải biết chi tiết nội bộ của phía kia. Đó là cơ sở để Bridge cải thiện khả năng mở rộng, thay thế và kiểm thử trong dài hạn.
