# Dùng Factory để tập trung logic lựa chọn backend

Trong Bridge, abstraction cần một implementation để thực hiện phần việc cụ thể. Khi hệ thống có nhiều backend, việc chọn và khởi tạo backend nên được đặt ở một điểm lắp ráp rõ ràng. Factory giúp tập trung ánh xạ từ cấu hình hoặc yêu cầu của ứng dụng sang concrete implementor, trong khi abstraction chỉ nhận interface chung.

Trong module **SOFTWARE_DESIGN_DESIGN_PATTERN_STRUCTURAL_BRIDGE**, Factory hỗ trợ bước wiring (lắp ráp đối tượng): nó tạo implementation phù hợp, sau đó composition root truyền implementation đó vào abstraction qua constructor. Cách tổ chức này giữ cho mã nghiệp vụ không phải tự kiểm tra cấu hình, tạo lớp cụ thể hoặc chứa nhánh theo từng backend.

## Bài toán: nhiều định dạng xuất báo cáo

Giả sử hệ thống có hai loại báo cáo:

- **Báo cáo doanh thu** tổng hợp doanh thu theo tháng.
- **Báo cáo tồn kho** tổng hợp số lượng hàng hóa.

Người dùng có thể xuất mỗi loại báo cáo thành CSV, HTML hoặc JSON. Đây là hai chiều biến thể:

| Chiều | Vai trò Bridge | Các biến thể |
|---|---|---|
| Nội dung nghiệp vụ | Abstraction / Refined Abstraction | **BaoCao**, **BaoCaoDoanhThu**, **BaoCaoTonKho** |
| Định dạng đầu ra | Implementor / Concrete Implementor | **BoKetXuat**, **KetXuatCsv**, **KetXuatHtml**, **KetXuatJson** |

Nếu mỗi lớp báo cáo tự tạo backend, mã nghiệp vụ sẽ phụ thuộc trực tiếp vào các lớp định dạng. Khi thêm định dạng mới, nhiều lớp báo cáo có thể phải sửa. Factory gom việc lựa chọn backend vào một nơi và trả về kiểu **BoKetXuat**.

## Cấu trúc phụ thuộc mong muốn

~~~mermaid
classDiagram
    class BaoCao {
        -BoKetXuat boKetXuat
        +xuat() String
        #taoDuLieu() DuLieuBaoCao
    }
    class BaoCaoDoanhThu
    class BaoCaoTonKho
    class BoKetXuat {
        <<interface>>
        +ketXuat(duLieu) String
    }
    class KetXuatCsv
    class KetXuatHtml
    class KetXuatJson
    class BoKetXuatFactory {
        +tao(dinhDang) BoKetXuat
    }
    BaoCao <|-- BaoCaoDoanhThu
    BaoCao <|-- BaoCaoTonKho
    BaoCao o--> BoKetXuat : composition
    BoKetXuat <|.. KetXuatCsv
    BoKetXuat <|.. KetXuatHtml
    BoKetXuat <|.. KetXuatJson
    BoKetXuatFactory ..> BoKetXuat : tạo
    BoKetXuatFactory ..> KetXuatCsv
    BoKetXuatFactory ..> KetXuatHtml
    BoKetXuatFactory ..> KetXuatJson
~~~

Factory biết các concrete implementor vì nhiệm vụ của nó là tạo chúng. Abstraction chỉ biết interface **BoKetXuat**. Client hoặc composition root biết Factory và cấu hình, rồi ghép đối tượng báo cáo với backend được chọn.

## Định nghĩa mô hình dữ liệu và hợp đồng backend

Trước tiên, tạo mô hình trung gian chứa nội dung báo cáo. Mô hình này không chứa lệnh CSV, HTML hay JSON:

~~~java
import java.util.List;
import java.util.Objects;

record DuLieuBaoCao(
        String tieuDe,
        List<String> cot,
        List<List<String>> dong) {

    DuLieuBaoCao {
        tieuDe = Objects.requireNonNull(tieuDe);
        cot = List.copyOf(Objects.requireNonNull(cot));
        dong = Objects.requireNonNull(dong).stream()
                .map(List::copyOf)
                .toList();
    }
}
~~~

Interface **BoKetXuat** định nghĩa thao tác mà mọi backend phải thực hiện:

~~~java
interface BoKetXuat {
    String ketXuat(DuLieuBaoCao duLieu);
}
~~~

Các concrete implementor nhận cùng một kiểu dữ liệu và tạo đầu ra theo định dạng riêng. Hợp đồng này giúp báo cáo không cần biết chi tiết thư viện hoặc giao thức của backend.

## Cài đặt các concrete implementor

Ví dụ CSV tạo các dòng phân tách bằng dấu phẩy. Hàm escape xử lý dấu phẩy, dấu nháy kép và xuống dòng trong giá trị:

~~~java
import java.util.List;

final class KetXuatCsv implements BoKetXuat {
    @Override
    public String ketXuat(DuLieuBaoCao duLieu) {
        StringBuilder out = new StringBuilder();
        out.append(escape(duLieu.tieuDe())).append('\n');
        out.append(String.join(",", duLieu.cot().stream()
                .map(KetXuatCsv::escape)
                .toList())).append('\n');

        for (List<String> dong : duLieu.dong()) {
            out.append(String.join(",", dong.stream()
                    .map(KetXuatCsv::escape)
                    .toList())).append('\n');
        }
        return out.toString();
    }

    private static String escape(String value) {
        String escaped = value.replace("\"", "\"\"");
        if (escaped.contains(",") || escaped.contains("\"")
                || escaped.contains("\n") || escaped.contains("\r")) {
            return "\"" + escaped + "\"";
        }
        return escaped;
    }
}
~~~

HTML cần mã hóa ký tự đặc biệt trước khi chèn dữ liệu vào markup:

~~~java
import java.util.List;

final class KetXuatHtml implements BoKetXuat {
    @Override
    public String ketXuat(DuLieuBaoCao duLieu) {
        StringBuilder out = new StringBuilder("<h1>");
        out.append(escape(duLieu.tieuDe())).append("</h1><table><thead><tr>");
        for (String cot : duLieu.cot()) {
            out.append("<th>").append(escape(cot)).append("</th>");
        }
        out.append("</tr></thead><tbody>");

        for (List<String> dong : duLieu.dong()) {
            out.append("<tr>");
            for (String o : dong) {
                out.append("<td>").append(escape(o)).append("</td>");
            }
            out.append("</tr>");
        }
        return out.append("</tbody></table>").toString();
    }

    private static String escape(String value) {
        return value.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("'", "&#39;");
    }
}
~~~

JSON biểu diễn tiêu đề, cột và từng dòng thành các trường dữ liệu. Ví dụ rút gọn sau minh họa cấu trúc; trong ứng dụng thực tế, nên dùng thư viện JSON để xử lý đầy đủ các ký tự điều khiển và kiểu dữ liệu:

~~~java
import java.util.List;

final class KetXuatJson implements BoKetXuat {
    @Override
    public String ketXuat(DuLieuBaoCao duLieu) {
        StringBuilder out = new StringBuilder("{");
        out.append("\"title\":\"").append(escape(duLieu.tieuDe())).append("\",");
        out.append("\"columns\":").append(array(duLieu.cot())).append(",");
        out.append("\"rows\":[");

        for (int i = 0; i < duLieu.dong().size(); i++) {
            if (i > 0) out.append(",");
            out.append(array(duLieu.dong().get(i)));
        }
        return out.append("]}").toString();
    }

    private static String array(List<String> values) {
        return values.stream()
                .map(value -> "\"" + escape(value) + "\"")
                .collect(java.util.stream.Collectors.joining(",", "[", "]"));
    }

    private static String escape(String value) {
        return value.replace("\\", "\\\\")
                .replace("\"", "\\\"")
                .replace("\n", "\\n")
                .replace("\r", "\\r")
                .replace("\t", "\\t");
    }
}
~~~

Các lớp trên chỉ minh họa cách tạo đầu ra và có thể được đặt trong các file riêng. Điều quan trọng đối với Bridge là chúng cùng thực hiện **BoKetXuat** và không phụ thuộc vào **BaoCaoDoanhThu** hoặc **BaoCaoTonKho**.

## Xây dựng Factory để chọn backend

Factory tập trung việc chuyển cấu hình định dạng thành concrete implementor. Dùng enum giúp giới hạn các lựa chọn hợp lệ:

~~~java
enum DinhDangBaoCao {
    CSV,
    HTML,
    JSON
}
~~~

Factory nhận chuỗi cấu hình, chuẩn hóa chữ hoa/thường, kiểm tra giá trị và trả về interface **BoKetXuat**:

~~~java
import java.util.Locale;

final class BoKetXuatFactory {
    private BoKetXuatFactory() {
    }

    static BoKetXuat tao(String cauHinh) {
        if (cauHinh == null || cauHinh.isBlank()) {
            throw new IllegalArgumentException(
                    "Phải chỉ định định dạng báo cáo: CSV, HTML hoặc JSON.");
        }

        final DinhDangBaoCao dinhDang;
        try {
            dinhDang = DinhDangBaoCao.valueOf(
                    cauHinh.trim().toUpperCase(Locale.ROOT));
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException(
                    "Định dạng không được hỗ trợ: " + cauHinh, ex);
        }

        return switch (dinhDang) {
            case CSV -> new KetXuatCsv();
            case HTML -> new KetXuatHtml();
            case JSON -> new KetXuatJson();
        };
    }
}
~~~

Factory trả về **BoKetXuat**, không trả về **KetXuatCsv** hay **KetXuatHtml** theo kiểu cụ thể. Vì vậy, code gọi Factory có thể dùng kết quả theo hợp đồng chung. Khi thêm định dạng, cần thêm lựa chọn enum, concrete implementor và nhánh tạo tương ứng; các lớp báo cáo không cần biết tên lớp mới.

Đây là một **Simple Factory**: một lớp tập trung quyết định và tạo đối tượng dựa trên đầu vào. Nó hữu ích cho ví dụ có tập backend hữu hạn. Nếu cần nhiều họ Factory có thể thay thế bằng kế thừa, có thể cân nhắc Factory Method; nếu backend được cung cấp bởi plugin hoặc module độc lập, registry hoặc cơ chế dependency injection có thể phù hợp hơn.

## Giữ abstraction độc lập với backend

Lớp **BaoCao** nhận backend qua constructor. Phương thức **xuat()** lấy dữ liệu nghiệp vụ rồi ủy quyền phần định dạng:

~~~java
import java.util.Objects;

abstract class BaoCao {
    private final BoKetXuat boKetXuat;

    protected BaoCao(BoKetXuat boKetXuat) {
        this.boKetXuat = Objects.requireNonNull(boKetXuat);
    }

    protected abstract DuLieuBaoCao taoDuLieu();

    public final String xuat() {
        return boKetXuat.ketXuat(taoDuLieu());
    }
}
~~~

Hai refined abstraction chỉ chứa quy tắc tạo dữ liệu theo nghiệp vụ:

~~~java
import java.util.List;

final class BaoCaoDoanhThu extends BaoCao {
    BaoCaoDoanhThu(BoKetXuat boKetXuat) {
        super(boKetXuat);
    }

    @Override
    protected DuLieuBaoCao taoDuLieu() {
        return new DuLieuBaoCao(
                "Báo cáo doanh thu",
                List.of("Tháng", "Doanh thu"),
                List.of(
                        List.of("01/2026", "120000000"),
                        List.of("02/2026", "135000000")));
    }
}

final class BaoCaoTonKho extends BaoCao {
    BaoCaoTonKho(BoKetXuat boKetXuat) {
        super(boKetXuat);
    }

    @Override
    protected DuLieuBaoCao taoDuLieu() {
        return new DuLieuBaoCao(
                "Báo cáo tồn kho",
                List.of("Mã hàng", "Số lượng"),
                List.of(
                        List.of("SP-01", "35"),
                        List.of("SP-02", "18")));
    }
}
~~~

Không có lớp báo cáo nào gọi **new KetXuatCsv()** hoặc kiểm tra định dạng. Nó chỉ nhận **BoKetXuat** và gọi hợp đồng. Điều đó giữ hai chiều thay đổi độc lập.

## Composition root dùng Factory để lắp ráp

Composition root đọc cấu hình, yêu cầu Factory tạo backend và truyền backend vào abstraction:

~~~java
import java.util.List;

public class BaoCaoDemo {
    public static void main(String[] args) {
        String dinhDang = System.getProperty("baoCao.dinhDang", "CSV");

        BoKetXuat boKetXuat = BoKetXuatFactory.tao(dinhDang);

        List<BaoCao> cacBaoCao = List.of(
                new BaoCaoDoanhThu(boKetXuat),
                new BaoCaoTonKho(boKetXuat));

        for (BaoCao baoCao : cacBaoCao) {
            System.out.println(baoCao.xuat());
        }
    }
}
~~~

Chạy chương trình với các cấu hình khác nhau:

~~~bash
javac *.java
java -DbaoCao.dinhDang=CSV BaoCaoDemo
java -DbaoCao.dinhDang=HTML BaoCaoDemo
java -DbaoCao.dinhDang=JSON BaoCaoDemo
~~~

Mỗi lần chạy, Factory tạo backend theo cấu hình. Cùng các đối tượng abstraction **BaoCaoDoanhThu** và **BaoCaoTonKho** được dùng để tạo dữ liệu; phần đầu ra thay đổi theo concrete implementor được tiêm vào. Nếu không truyền system property, chương trình dùng mặc định CSV. Nếu cấu hình sai, Factory báo lỗi sớm thay vì âm thầm chọn một backend khác.

## Theo dõi quá trình tạo và sử dụng đối tượng

~~~mermaid
sequenceDiagram
    participant C as Client / Composition Root
    participant F as BoKetXuatFactory
    participant A as BaoCaoDoanhThu
    participant I as BoKetXuat
    C->>F: tao("JSON")
    F->>F: phân tích cấu hình
    F-->>C: KetXuatJson qua BoKetXuat
    C->>A: new BaoCaoDoanhThu(boKetXuat)
    C->>A: xuat()
    A->>A: taoDuLieu()
    A->>I: ketXuat(duLieu)
    Note over I: Runtime object là KetXuatJson
    I-->>A: chuỗi JSON
    A-->>C: kết quả xuất
~~~

Factory chỉ tham gia lúc tạo và lắp ráp backend. Khi gọi **xuat()**, abstraction giao tiếp trực tiếp với implementor đã được tiêm vào. Không có lời gọi Factory nào bên trong **BaoCao.xuat()**, vì lựa chọn backend là trách nhiệm cấu hình và composition root, không phải logic nghiệp vụ của từng báo cáo.

## Thay backend mà không sửa lớp báo cáo

Với trường **boKetXuat** là **final**, mỗi đối tượng báo cáo giữ backend đã chọn trong suốt vòng đời của nó. Muốn tạo báo cáo bằng backend khác, composition root có thể yêu cầu Factory tạo implementation mới và khởi tạo abstraction mới:

~~~java
BoKetXuat csv = BoKetXuatFactory.tao("CSV");
BoKetXuat json = BoKetXuatFactory.tao("JSON");

BaoCao baoCaoCsv = new BaoCaoDoanhThu(csv);
BaoCao baoCaoJson = new BaoCaoDoanhThu(json);

System.out.println(baoCaoCsv.xuat());
System.out.println(baoCaoJson.xuat());
~~~

Hai đối tượng báo cáo dùng cùng quy tắc nghiệp vụ nhưng tạo đầu ra theo backend khác nhau. Nếu ứng dụng cần đổi backend ngay trên cùng một đối tượng đang chạy, phải thiết kế khả năng thay thế đó một cách tường minh, chẳng hạn một phương thức **setBoKetXuat(...)** có kiểm soát hoặc một provider trả về implementor theo từng lần gọi. Khi đó cần xem xét tính nhất quán, đồng bộ luồng và thời điểm thay đổi cấu hình. Factory tự nó không thay đổi tham chiếu đã được lưu trong một đối tượng.

## Kiểm thử Factory và các tổ hợp

Factory nên có kiểm thử cho từng lựa chọn hợp lệ và cấu hình sai:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class BoKetXuatFactoryTest {
    @Test
    void taoDungBackendTheoCauHinh() {
        assertInstanceOf(KetXuatCsv.class, BoKetXuatFactory.tao("csv"));
        assertInstanceOf(KetXuatHtml.class, BoKetXuatFactory.tao("HTML"));
        assertInstanceOf(KetXuatJson.class, BoKetXuatFactory.tao(" json "));
    }

    @Test
    void tuChoiCauHinhKhongHopLe() {
        assertThrows(
                IllegalArgumentException.class,
                () -> BoKetXuatFactory.tao("XML"));
    }

    @Test
    void tuChoiCauHinhRong() {
        assertThrows(
                IllegalArgumentException.class,
                () -> BoKetXuatFactory.tao("  "));
    }
}
~~~

Có thể kiểm tra mọi tổ hợp abstraction/backend bằng một contract test đơn giản:

~~~java
import org.junit.jupiter.api.Test;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;

class BaoCaoBackendContractTest {
    @Test
    void moiBackendDeXuatDuocMoiLoaiBaoCao() {
        for (String format : List.of("CSV", "HTML", "JSON")) {
            BoKetXuat backend = BoKetXuatFactory.tao(format);
            List<BaoCao> reports = List.of(
                    new BaoCaoDoanhThu(backend),
                    new BaoCaoTonKho(backend));

            for (BaoCao report : reports) {
                String output = report.xuat();
                assertNotNull(output);
                assertFalse(output.isBlank());
            }
        }
    }
}
~~~

Contract test xác nhận mỗi backend có thể xử lý dữ liệu từ cả hai loại báo cáo. Ngoài ra, nên có kiểm thử định dạng cụ thể cho CSV, HTML và JSON, cũng như kiểm thử escaping đối với dữ liệu chứa dấu phẩy, dấu nháy, ký tự HTML hoặc ký tự điều khiển JSON.

## Những lỗi thường gặp khi wiring bằng Factory

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Gọi Factory bên trong từng phương thức nghiệp vụ của abstraction | Lựa chọn backend bị trộn với logic báo cáo và có thể tạo backend lặp lại. | Chọn backend ở composition root và tiêm qua constructor. |
| Factory trả về kiểu concrete cho client | Client lại phụ thuộc vào từng lớp backend. | Trả về interface **BoKetXuat**. |
| Mỗi lớp báo cáo có một switch chọn định dạng riêng | Quy tắc lựa chọn bị sao chép và dễ không nhất quán. | Gom mapping cấu hình vào một Factory. |
| Cấu hình không hợp lệ tự động rơi về backend mặc định | Lỗi cấu hình bị che giấu và đầu ra có thể sai. | Báo lỗi rõ ràng hoặc định nghĩa fallback có chủ đích. |
| Factory chứa cả truy vấn dữ liệu nghiệp vụ | Factory vượt quá trách nhiệm tạo implementor. | Để refined abstraction tạo dữ liệu; Factory chỉ tạo backend. |
| Nghĩ rằng gọi Factory lần nữa sẽ thay backend trong đối tượng cũ | Tham chiếu **final** vẫn giữ implementation ban đầu. | Tạo abstraction mới hoặc thiết kế API thay thế có kiểm soát. |

## Khi nào nên dùng Factory, khi nào nên dùng cơ chế khác?

Simple Factory phù hợp khi số backend hữu hạn và quy tắc chọn tương đối ổn định. Nó làm rõ một điểm tạo đối tượng và tránh để client phụ thuộc concrete class.

Nếu backend được mở rộng bởi plugin bên ngoài, danh sách backend thay đổi khi chạy hoặc cần cấu hình phức tạp theo môi trường, có thể dùng registry, Service Provider Interface hoặc dependency injection container. Những cơ chế đó vẫn nên trả về interface implementor để abstraction giữ nguyên ranh giới Bridge.

Factory và Bridge giải quyết hai vấn đề liên quan nhưng khác nhau:

- **Bridge** tổ chức quan hệ giữa abstraction và implementation để hai chiều biến thể có thể phát triển độc lập.
- **Factory** quyết định và tạo concrete implementation phù hợp tại thời điểm lắp ráp.

Có Factory không tự động tạo thành Bridge. Nếu abstraction vẫn gọi trực tiếp các lớp backend hoặc chứa logic định dạng, việc tạo đối tượng tập trung chưa tách được hai chiều trách nhiệm.

## Checklist review wiring

Trước khi hoàn tất wiring, hãy xác nhận:

1. Factory nhận cấu hình rõ ràng và từ chối giá trị không hợp lệ.
2. Factory trả về interface implementor, không làm rò rỉ kiểu concrete ra client nghiệp vụ.
3. Chỉ composition root hoặc tầng cấu hình chịu trách nhiệm gọi Factory.
4. Abstraction nhận implementor qua constructor hoặc một cơ chế injection có chủ đích.
5. Các refined abstraction không tự tạo hoặc lựa chọn backend.
6. Có thể đổi cấu hình backend mà không sửa mã của các lớp báo cáo.
7. Các backend đều vượt qua contract test cho các loại báo cáo hiện có.
8. Chính sách thay backend khi chạy được thiết kế riêng nếu ứng dụng thực sự cần.

Khi Factory tập trung việc tạo backend và composition root thực hiện ghép đối tượng, Bridge giữ được ranh giới của nó: abstraction tập trung vào nghiệp vụ, implementor tập trung vào cách thực thi, còn lựa chọn concrete implementation nằm ở nơi cấu hình ứng dụng.

Với các ví dụ dùng **record**, **switch expression** và **Stream.toList()**, sử dụng JDK 17 trở lên. Có thể đặt các kiểu trong cùng package ở các file riêng: **DuLieuBaoCao.java**, **BoKetXuat.java**, **DinhDangBaoCao.java**, **KetXuatCsv.java**, **KetXuatHtml.java**, **KetXuatJson.java**, **BoKetXuatFactory.java**, **BaoCao.java**, **BaoCaoDoanhThu.java**, **BaoCaoTonKho.java** và **BaoCaoDemo.java**. Các import trong từng khối mã thuộc file tương ứng; không lặp import khi ghép nhiều khối vào một file. Đặt kiểm thử JUnit trong test source root riêng.
