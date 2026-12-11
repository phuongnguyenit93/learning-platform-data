# Bảo vệ bất biến nghiệp vụ khi bổ sung abstraction mới

Bridge cho phép bổ sung các biến thể abstraction mà không phải tạo một lớp con cho từng implementation. Tuy nhiên, mỗi abstraction mới vẫn phải giữ đúng các quy tắc nghiệp vụ mà client đang dựa vào. Nếu một lớp con bỏ qua kiểm tra đầu vào, làm mất thông tin bắt buộc hoặc thay đổi ý nghĩa thao tác, thiết kế có thể mở rộng về mặt cấu trúc nhưng không còn đúng về mặt hành vi.

Trong module **SOFTWARE_DESIGN_DESIGN_PATTERN_STRUCTURAL_BRIDGE**, abstraction chứa chính sách ở mức nghiệp vụ và cộng tác với implementation qua composition. Khi thêm refined abstraction, cần giữ các bất biến chung trong abstraction gốc, kiểm tra bất biến riêng của biến thể mới và bảo đảm concrete implementor nhận được một yêu cầu hợp lệ, đầy đủ ngữ nghĩa.

## Bất biến nghiệp vụ là gì?

Bất biến (invariant) là điều kiện phải luôn đúng ở những ranh giới mà thiết kế quy định, chẳng hạn sau khi một đối tượng được tạo và trước hoặc sau khi một thao tác công khai hoàn tất. Bất biến giúp bảo vệ trạng thái và ý nghĩa nghiệp vụ trong suốt vòng đời đối tượng.

Với hệ thống gửi thông báo, một số bất biến chung có thể là:

- Người nhận phải có giá trị và không chỉ chứa khoảng trắng.
- Nội dung thông báo phải có giá trị và không chỉ chứa khoảng trắng.
- Mỗi thông điệp phải có mức ưu tiên hợp lệ.
- Metadata phải hợp lệ và không bị thay đổi ngoài ý muốn sau khi gửi.
- Mọi kênh gửi phải giữ nguyên ý nghĩa của người nhận, nội dung và mức ưu tiên theo hợp đồng.

Một refined abstraction có thể bổ sung bất biến riêng. Ví dụ, thông báo bảo mật phải có mã sự cố để người nhận tra cứu. Điều kiện riêng đó được kiểm tra khi tạo đối tượng thông báo bảo mật; nó không được làm mất các bất biến chung của mọi thông báo.

## Phân biệt ba lớp trách nhiệm

Khi thiết kế Bridge, hãy phân biệt:

| Nơi đặt quy tắc | Ví dụ | Lý do |
|---|---|---|
| Abstraction gốc | Người nhận và nội dung không được rỗng; mức ưu tiên luôn hợp lệ. | Mọi biến thể nghiệp vụ đều phải tuân thủ. |
| Refined abstraction | Thông báo bảo mật phải có mã sự cố; thông báo khẩn cấp có mức ưu tiên cao. | Đây là quy tắc chỉ áp dụng cho một biến thể nghiệp vụ. |
| Concrete implementor | Email chuyển mức ưu tiên thành header; SMS biểu diễn mức ưu tiên bằng tiền tố hoặc metadata theo quy ước kênh. | Đây là cách thực thi trên từng hạ tầng, phải giữ ngữ nghĩa hợp đồng. |

Không nên đưa quy tắc nghiệp vụ chung vào từng kênh gửi, vì khi thêm kênh mới ta có thể quên lặp lại một điều kiện quan trọng. Cũng không nên đưa chi tiết SDK email hoặc SMS vào abstraction, vì khi đổi nhà cung cấp, logic nghiệp vụ sẽ phải thay đổi theo.

## Cấu trúc Bridge bảo vệ bất biến

Ví dụ dùng abstraction ThongBao, hai refined abstraction là ThongBaoThuong và ThongBaoKhanCap, còn KenhGui là implementor. Một biến thể mới là ThongBaoBaoMat, có thêm điều kiện về mã sự cố.

~~~mermaid
classDiagram
    class ThongBao {
        -KenhGui kenh
        +gui(nguoiNhan, noiDung)
        #mucUuTien()
        #metadata()
    }
    class ThongBaoThuong
    class ThongBaoKhanCap
    class ThongBaoBaoMat {
        -String maSuCo
    }
    class KenhGui {
        <<interface>>
        +gui(ThongDiep)
    }
    class KenhEmail
    class KenhSms
    class ThongDiep {
        +String nguoiNhan
        +String noiDung
        +MucUuTien uuTien
        +Map metadata
    }
    ThongBao <|-- ThongBaoThuong
    ThongBao <|-- ThongBaoKhanCap
    ThongBao <|-- ThongBaoBaoMat
    ThongBao o--> KenhGui
    KenhGui <|.. KenhEmail
    KenhGui <|.. KenhSms
    ThongBao ..> ThongDiep : tạo thông điệp hợp lệ
~~~

Abstraction giữ một tham chiếu đến KenhGui và sở hữu luồng gửi chung. Các lớp con chỉ cung cấp khác biệt nghiệp vụ như mức ưu tiên hoặc metadata bổ sung. Concrete implementor chuyển thông điệp đã hợp lệ sang cách biểu diễn phù hợp với kênh.

## Đưa bất biến chung vào một đối tượng dữ liệu bất biến

Một cách bảo vệ dữ liệu là tạo một kiểu dữ liệu trung gian có constructor kiểm tra các điều kiện bắt buộc. Ví dụ sau dùng record của Java 16 trở lên:

~~~java
import java.util.Map;
import java.util.Objects;

enum MucUuTien {
    THONG_THUONG,
    CAO,
    KHAN_CAP
}

record ThongDiep(
        String nguoiNhan,
        String noiDung,
        MucUuTien uuTien,
        Map<String, String> metadata) {

    ThongDiep {
        nguoiNhan = Objects.requireNonNull(
                nguoiNhan, "Người nhận không được null").strip();
        if (nguoiNhan.isBlank()) {
            throw new IllegalArgumentException(
                    "Người nhận không được để trống.");
        }

        noiDung = Objects.requireNonNull(
                noiDung, "Nội dung không được null").strip();
        if (noiDung.isBlank()) {
            throw new IllegalArgumentException(
                    "Nội dung không được để trống.");
        }

        Objects.requireNonNull(uuTien, "Mức ưu tiên không được null");
        metadata = Map.copyOf(
                Objects.requireNonNull(metadata, "Metadata không được null"));
    }
}
~~~

Constructor của ThongDiep chuẩn hóa khoảng trắng ở hai trường văn bản, từ chối giá trị rỗng và tạo bản sao bất biến của metadata. Vì vậy, mọi ThongDiep được tạo thành công đều đáp ứng các bất biến này. Concrete implementor nhận một đối tượng đã được xác thực thay vì các tham số rời rạc có thể không nhất quán.

Đối tượng dữ liệu bất biến cũng ngăn kênh gửi thay đổi metadata dùng chung sau khi abstraction đã tạo thông điệp. Nếu cần thay đổi nội dung, hãy tạo một ThongDiep mới và kiểm tra lại các bất biến qua constructor.

## Giữ luồng gửi chung trong abstraction gốc

Interface implementation cần mô tả thao tác gửi và lỗi thuộc hợp đồng:

~~~java
import java.util.Objects;

enum KenhGuiErrorCode {
    UNAVAILABLE,
    TIMEOUT,
    RECIPIENT_REJECTED,
    UNSUPPORTED_FEATURE
}

final class KenhGuiException extends Exception {
    private final KenhGuiErrorCode code;

    KenhGuiException(
            KenhGuiErrorCode code,
            String message,
            Throwable cause) {
        super(message, cause);
        this.code = Objects.requireNonNull(code);
    }

    public KenhGuiErrorCode code() {
        return code;
    }
}

interface KenhGui {
    void gui(ThongDiep thongDiep) throws KenhGuiException;
}
~~~

Abstraction có thể dùng một phương thức mẫu (template method) để giữ thứ tự xử lý ổn định. Phương thức công khai được đánh dấu final, vì vậy lớp con không thể ghi đè và bỏ qua bước tạo thông điệp hợp lệ:

~~~java
import java.util.Map;
import java.util.Objects;

abstract class ThongBao {
    private final KenhGui kenh;

    protected ThongBao(KenhGui kenh) {
        this.kenh = Objects.requireNonNull(kenh);
    }

    public final void gui(String nguoiNhan, String noiDung)
            throws KenhGuiException {
        ThongDiep thongDiep = new ThongDiep(
                nguoiNhan,
                noiDung,
                mucUuTien(),
                metadata());
        kenh.gui(thongDiep);
    }

    protected abstract MucUuTien mucUuTien();

    protected Map<String, String> metadata() {
        return Map.of();
    }
}
~~~

Luồng chung luôn thực hiện cùng một thứ tự:

1. Lấy mức ưu tiên do refined abstraction xác định.
2. Lấy metadata bổ sung của biến thể (nếu có).
3. Tạo ThongDiep; constructor xác thực các bất biến chung.
4. Chỉ khi tạo thông điệp thành công, abstraction mới gọi KenhGui.gui(...).

Nếu người nhận hoặc nội dung không hợp lệ, ngoại lệ phát sinh trước khi kênh gửi được gọi. Điều này giữ cho mọi biến thể có cùng quy tắc đầu vào và không tạo tác dụng phụ ở implementation với dữ liệu không hợp lệ.

## Bổ sung refined abstraction mà không phá bất biến chung

Hai biến thể cơ bản có thể cung cấp mức ưu tiên khác nhau:

~~~java
final class ThongBaoThuong extends ThongBao {
    ThongBaoThuong(KenhGui kenh) {
        super(kenh);
    }

    @Override
    protected MucUuTien mucUuTien() {
        return MucUuTien.THONG_THUONG;
    }
}

final class ThongBaoKhanCap extends ThongBao {
    ThongBaoKhanCap(KenhGui kenh) {
        super(kenh);
    }

    @Override
    protected MucUuTien mucUuTien() {
        return MucUuTien.KHAN_CAP;
    }
}
~~~

Giả sử cần thêm loại thông báo bảo mật. Biến thể này phải có mã sự cố không rỗng. Nó kiểm tra điều kiện riêng trong constructor và cung cấp metadata cho luồng gửi chung:

~~~java
final class ThongBaoBaoMat extends ThongBao {
    private final String maSuCo;

    ThongBaoBaoMat(KenhGui kenh, String maSuCo) {
        super(kenh);
        this.maSuCo = Objects.requireNonNull(
                maSuCo, "Mã sự cố không được null").strip();
        if (this.maSuCo.isBlank()) {
            throw new IllegalArgumentException(
                    "Thông báo bảo mật phải có mã sự cố.");
        }
    }

    @Override
    protected MucUuTien mucUuTien() {
        return MucUuTien.KHAN_CAP;
    }

    @Override
    protected Map<String, String> metadata() {
        return Map.of("maSuCo", maSuCo);
    }
}
~~~

ThongBaoBaoMat có thêm bất biến riêng nhưng vẫn dùng cùng phương thức gui(...) cuối cùng của lớp gốc. Vì vậy, thông báo bảo mật phải có mã sự cố, đồng thời vẫn phải có người nhận hợp lệ, nội dung hợp lệ và mức ưu tiên hợp lệ. Không cần tạo một lớp riêng cho từng tổ hợp giữa loại thông báo và kênh gửi.

## Concrete implementor phải giữ ngữ nghĩa của thông điệp

Kênh gửi chịu trách nhiệm chuyển ThongDiep sang giao thức hoặc SDK cụ thể. Hợp đồng cần quy định rằng implementation phải giữ nguyên ý nghĩa của người nhận, nội dung, mức ưu tiên và metadata:

- KenhEmail có thể ánh xạ mức ưu tiên sang header hoặc trường ưu tiên của nhà cung cấp.
- KenhSms có thể dùng tiền tố hoặc metadata theo quy ước của hệ thống nhận.
- Cả hai phải giữ mã sự cố của thông báo bảo mật để hệ thống nhận có thể tra cứu.
- Nếu một kênh không thể biểu diễn một thuộc tính bắt buộc, nó phải báo lỗi thuộc hợp đồng, chẳng hạn UNSUPPORTED_FEATURE; không được âm thầm bỏ thuộc tính hoặc hạ mức ưu tiên.

Ví dụ khung implementation:

~~~java
final class KenhEmail implements KenhGui {
    @Override
    public void gui(ThongDiep thongDiep) throws KenhGuiException {
        // Chuyển người nhận, nội dung, mức ưu tiên và metadata
        // sang request của nhà cung cấp email.
        // Chuyển exception của SDK thành KenhGuiException.
    }
}

final class KenhSms implements KenhGui {
    @Override
    public void gui(ThongDiep thongDiep) throws KenhGuiException {
        // Chuyển thông điệp sang định dạng SMS theo hợp đồng.
        // Không tự ý bỏ mã sự cố hoặc ý nghĩa mức ưu tiên.
    }
}
~~~

Các lớp trên là khung minh họa; phần giao tiếp mạng phụ thuộc SDK thực tế. Điểm cần giữ là concrete implementor xử lý chi tiết giao thức và ánh xạ lỗi, còn abstraction không cần biết tên lớp hoặc exception của nhà cung cấp.

## Kiểm tra một biến thể mới qua luồng cộng tác

Client có thể ghép một refined abstraction với một concrete implementor bất kỳ tương thích:

~~~java
KenhGui kenhEmail = new KenhEmail();
ThongBao thongBaoBaoMat =
        new ThongBaoBaoMat(kenhEmail, "INC-2026-042");

thongBaoBaoMat.gui(
        "security@example.com",
        "Phát hiện đăng nhập bất thường.");
~~~

Trình tự cộng tác:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as ThongBaoBaoMat
    participant E as kenh: KenhGui
    Note over E: Đối tượng runtime là KenhEmail
    C->>A: new ThongBaoBaoMat(kenhEmail, maSuCo)
    Note over A: Kiểm tra mã sự cố
    C->>A: gui(nguoiNhan, noiDung)
    activate A
    A->>A: mucUuTien() và metadata()
    A->>A: new ThongDiep(...)
    Note over A: Constructor kiểm tra bất biến chung
    A->>E: gui(thongDiep)
    E-->>A: Hoàn tất hoặc KenhGuiException
    A-->>C: Hoàn tất hoặc ngoại lệ
    deactivate A
~~~

Trong sơ đồ, KenhGui là kiểu của tham chiếu mà abstraction giữ; đối tượng runtime là KenhEmail. Lớp con không tự gọi SDK email và cũng không bỏ qua constructor xác thực của ThongDiep. Khi thay bằng KenhSms, luồng nghiệp vụ trong abstraction vẫn giống nhau; chỉ concrete implementor nhận lời gọi thay đổi.

## Nguyên tắc thay thế: giữ hợp đồng của lớp gốc

Khi thêm refined abstraction, cần tuân thủ nguyên tắc thay thế Liskov (Liskov Substitution Principle):

- Lớp con không được yêu cầu điều kiện đầu vào nghiêm ngặt hơn đối với các thao tác công khai kế thừa.
- Lớp con phải giữ các kết quả và cam kết mà lớp gốc đã công bố.
- Lớp con không được làm yếu hậu điều kiện, ví dụ nhận yêu cầu hợp lệ nhưng âm thầm bỏ nội dung hoặc thay mức ưu tiên.
- Lớp con có thể bổ sung bất biến riêng, nhưng phải bảo đảm bất biến chung của abstraction gốc vẫn đúng.

Trong ví dụ, ThongBaoBaoMat có thể yêu cầu thêm mã sự cố ở constructor vì đó là dữ liệu bắt buộc riêng để tạo biến thể này. Nhưng sau khi đối tượng được tạo, phương thức gui(nguoiNhan, noiDung) vẫn chấp nhận cùng loại đầu vào hợp lệ như các thông báo khác và vẫn tuân thủ hợp đồng chung.

Nếu một loại thông báo cần cách gửi hoàn toàn khác, chẳng hạn phải có chữ ký số hoặc xác nhận hai pha mà KenhGui hiện tại không thể biểu đạt, đừng ép nó vào hợp đồng bằng cách bỏ qua bước. Hãy mở rộng hợp đồng có chủ đích hoặc tách một capability/interface khác để mô tả đúng khả năng đó.

## Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Mỗi lớp con tự xác thực người nhận và nội dung | Quy tắc chung bị sao chép và dễ lệch nhau. | Giữ xác thực chung trong abstraction gốc hoặc kiểu dữ liệu bất biến. |
| Lớp con ghi đè phương thức gửi chung và bỏ qua kiểm tra | Một biến thể có thể tạo dữ liệu không hợp lệ. | Dùng template method final và các hook có phạm vi rõ ràng. |
| Đưa quy tắc khẩn cấp vào từng kênh email/SMS | Thêm kênh mới có thể quên áp dụng quy tắc nghiệp vụ. | Để refined abstraction xác định mức ưu tiên; kênh chỉ ánh xạ cách biểu diễn. |
| Implementation tự ý bỏ metadata không hiểu | Thông tin nghiệp vụ quan trọng bị mất. | Quy định metadata bắt buộc trong hợp đồng và báo UNSUPPORTED_FEATURE nếu không thể đáp ứng. |
| Để đối tượng thông điệp có thể thay đổi sau khi gửi | Một bên có thể làm thay đổi dữ liệu mà bên khác đang sử dụng. | Dùng kiểu bất biến và defensive copy cho collection. |
| Đưa mọi điều kiện riêng của từng loại vào abstraction gốc | Lớp gốc trở thành một tập điều kiện phân nhánh theo subtype. | Đặt bất biến riêng ở refined abstraction tương ứng. |

## Kiểm thử bất biến và hành vi thay thế

Nên kiểm tra các bất biến chung qua một bộ kiểm thử dùng lại cho mọi refined abstraction. Ví dụ với JUnit 5:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import java.util.Map;

final class KenhGuiGiaLap implements KenhGui {
    ThongDiep daNhan;

    @Override
    public void gui(ThongDiep thongDiep) {
        daNhan = thongDiep;
    }
}

class ThongBaoTest {
    @Test
    void moiBienTheDeuTuChoiNguoiNhanRong() throws Exception {
        KenhGuiGiaLap kenh = new KenhGuiGiaLap();
        ThongBao[] cacLoai = {
            new ThongBaoThuong(kenh),
            new ThongBaoKhanCap(kenh),
            new ThongBaoBaoMat(kenh, "INC-42")
        };

        for (ThongBao thongBao : cacLoai) {
            assertThrows(
                    IllegalArgumentException.class,
                    () -> thongBao.gui("   ", "Noi dung hop le"));
        }

        assertNull(kenh.daNhan);
    }

    @Test
    void thongBaoBaoMatPhaiCoMaSuCo() {
        KenhGuiGiaLap kenh = new KenhGuiGiaLap();

        assertThrows(
                IllegalArgumentException.class,
                () -> new ThongBaoBaoMat(kenh, "  "));
    }

    @Test
    void thongBaoBaoMatGuiDuocMaSuCoVaMucUuTien() throws Exception {
        KenhGuiGiaLap kenh = new KenhGuiGiaLap();
        ThongBao thongBao = new ThongBaoBaoMat(kenh, "INC-42");

        thongBao.gui("security@example.com", "Can kiem tra.");

        assertEquals(MucUuTien.KHAN_CAP, kenh.daNhan.uuTien());
        assertEquals("INC-42", kenh.daNhan.metadata().get("maSuCo"));
    }

    @Test
    void metadataKhongTheBiSuaSauKhiTaoThongDiep() {
        ThongDiep thongDiep = new ThongDiep(
                "ops@example.com",
                "Can kiem tra.",
                MucUuTien.CAO,
                Map.of("maSuCo", "INC-42"));

        assertThrows(
                UnsupportedOperationException.class,
                () -> thongDiep.metadata().put("maSuCo", "INC-99"));
    }
}
~~~

Bộ kiểm thử này xác nhận ba điều: các biến thể cùng giữ bất biến đầu vào chung; biến thể bảo mật thực thi điều kiện riêng; dữ liệu chuyển sang implementor giữ nguyên mức ưu tiên và metadata. Ngoài ra, cần có contract test riêng cho KenhGui để xác nhận mỗi concrete implementor không làm mất ý nghĩa thông điệp và ánh xạ lỗi theo hợp đồng.

## Checklist trước khi thêm refined abstraction

Trước khi đưa một biến thể mới vào hệ thống, hãy tự kiểm tra:

1. Những bất biến nào áp dụng cho mọi abstraction?
2. Những bất biến nào chỉ thuộc biến thể mới, và chúng được kiểm tra ở constructor hoặc phương thức nào?
3. Luồng công khai chung có được bảo vệ để lớp con không thể bỏ qua xác thực cần thiết không?
4. Dữ liệu gửi qua implementor có bất biến và bất biến sau khi tạo không?
5. Concrete implementor có giữ nguyên ý nghĩa nghiệp vụ của thông điệp không?
6. Lớp con có giữ các điều kiện đầu vào và cam kết đầu ra của lớp gốc không?
7. Có thể chạy lại cùng bộ kiểm thử bất biến trên tất cả refined abstraction và implementor không?

Một abstraction mới được thiết kế tốt sẽ mở rộng hành vi nghiệp vụ mà vẫn giữ các cam kết chung. Đặt bất biến chung ở ranh giới ổn định, bất biến riêng ở refined abstraction và chi tiết giao thức ở concrete implementor giúp Bridge vừa dễ mở rộng vừa duy trì tính đúng đắn của nghiệp vụ.
