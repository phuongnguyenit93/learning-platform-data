# Kết hợp nhiều thao tác triển khai để tạo một hành vi cấp cao

## Từ một yêu cầu nghiệp vụ đến nhiều thao tác triển khai

Trong Bridge, client thường gọi một thao tác có ý nghĩa ở mức nghiệp vụ trên **Abstraction**. Để hoàn thành thao tác đó, Abstraction có thể phối hợp nhiều thao tác nhỏ được khai báo bởi **Implementor**. Implementor định nghĩa hợp đồng cho cách thực hiện; Concrete Implementor hiện thực từng thao tác theo định dạng, nền tảng hoặc nhà cung cấp cụ thể.

Ví dụ, client muốn xuất một báo cáo doanh thu. Client chỉ cần gọi `xuat()` một lần. Bên trong, Abstraction có thể lần lượt yêu cầu Implementor:

1. Bắt đầu tài liệu và ghi tiêu đề.
2. Bắt đầu bảng với danh sách cột.
3. Ghi từng dòng dữ liệu.
4. Ghi dòng tổng kết.
5. Đóng bảng và hoàn tất tài liệu.

Một Concrete Implementor có thể chuyển các thao tác đó thành CSV; một Concrete Implementor khác có thể tạo HTML. Client vẫn gọi cùng một API `xuat()`, còn Abstraction vẫn điều phối cùng một quy trình nghiệp vụ.

Đây là điểm cộng tác quan trọng: **một hành vi cấp cao ở phía Abstraction được tạo thành từ chuỗi lời gọi đến nhiều thao tác ở phía Implementor**. Abstraction quyết định công việc cần làm và thứ tự nghiệp vụ; Concrete Implementor quyết định từng thao tác được biểu diễn ra sao.

## Cấu trúc và các vai trò tham gia

```mermaid
classDiagram
    class BaoCaoDoanhThu {
        -BoTrinhBayBaoCao boTrinhBay
        +xuat(duLieu) String
    }
    class BoTrinhBayBaoCao {
        <<interface>>
        +batDau(tieuDe)
        +batDauBang(cot)
        +ghiDong(cacO)
        +ketThucBang()
        +ketThuc() String
    }
    class TrinhBayCsv
    class TrinhBayHtml

    BaoCaoDoanhThu --> BoTrinhBayBaoCao : ủy quyền nhiều thao tác
    BoTrinhBayBaoCao <|.. TrinhBayCsv
    BoTrinhBayBaoCao <|.. TrinhBayHtml
```

| Vai trò | Trách nhiệm trong ví dụ |
|---|---|
| Client | Chọn báo cáo và cách trình bày, sau đó gọi `xuat()` để nhận kết quả. |
| Abstraction (`BaoCaoDoanhThu`) | Điều phối quy trình xuất báo cáo: tiêu đề, bảng, từng dòng và tổng doanh thu. |
| Implementor (`BoTrinhBayBaoCao`) | Khai báo các thao tác trình bày mà quy trình báo cáo cần. |
| Concrete Implementor (`TrinhBayCsv`, `TrinhBayHtml`) | Chuyển từng thao tác thành nội dung CSV hoặc HTML. |

Abstraction giữ tham chiếu đến interface `BoTrinhBayBaoCao`. Nó không cần biết cách tạo thẻ HTML hay cách escape dấu phẩy trong CSV. Ngược lại, Concrete Implementor không cần biết quy tắc tính tổng doanh thu hoặc lý do báo cáo có những cột nào; nó chỉ thực hiện hợp đồng trình bày.

## Trình tự cộng tác

Một lần gọi `xuat()` kích hoạt chuỗi lời gọi có thứ tự. Abstraction bắt đầu phiên xuất, gửi cấu trúc bảng, lặp qua dữ liệu và kết thúc phiên. Các thao tác có thể khác nhau về chi tiết ở từng Concrete Implementor, nhưng ý nghĩa của chúng được giữ ổn định theo hợp đồng.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as BaoCaoDoanhThu (Abstraction)
    participant I as BoTrinhBayBaoCao (Implementor)
    participant F as TrinhBayCsv hoặc TrinhBayHtml

    C->>A: xuat(duLieu)
    A->>I: batDau(tieuDe)
    I->>F: tạo phần mở đầu
    A->>I: batDauBang(cot)
    I->>F: tạo tiêu đề bảng
    loop Mỗi dòng dữ liệu
        A->>I: ghiDong(cacO)
        I->>F: trình bày một dòng
    end
    A->>I: ghiDong(dongTong)
    I->>F: trình bày dòng tổng
    A->>I: ketThucBang()
    I->>F: đóng bảng
    A->>I: ketThuc()
    I-->>A: nội dung báo cáo
    A-->>C: kết quả xuất
```

Thứ tự trên thuộc về quy trình báo cáo. Cách một dòng được ghi ra thuộc về Implementor. Ví dụ, `TrinhBayHtml` tạo `<tr>` và `<td>`, trong khi `TrinhBayCsv` ghi các trường được phân tách bằng dấu phẩy. Abstraction không phải viết hai quy trình riêng cho hai định dạng.

## Ví dụ Java: xuất báo cáo doanh thu dưới dạng CSV hoặc HTML

Ví dụ sau gom các kiểu vào một lớp ngoài để có thể lưu thành `BridgeCollaborationDemo.java`. Chương trình dùng Java 9 trở lên vì sử dụng `List.of()`.

```java
import java.util.List;
import java.util.Objects;

public class BridgeCollaborationDemo {
    // Implementor: tập hợp các thao tác trình bày cấp thấp.
    interface BoTrinhBayBaoCao {
        void batDau(String tieuDe);
        void batDauBang(List<String> cacCot);
        void ghiDong(List<String> cacO);
        void ketThucBang();
        String ketThuc();
    }

    // Concrete Implementor: chuyển các thao tác thành CSV.
    static final class TrinhBayCsv implements BoTrinhBayBaoCao {
        private final StringBuilder noiDung = new StringBuilder();

        @Override
        public void batDau(String tieuDe) {
            noiDung.setLength(0);
            // Dòng chú thích giữ tiêu đề ở đầu tệp CSV.
            noiDung.append("# ")
                    .append(tieuDe.replace("\r", " ").replace("\n", " "))
                    .append('\n');
        }

        @Override
        public void batDauBang(List<String> cacCot) {
            ghiDong(cacCot);
        }

        @Override
        public void ghiDong(List<String> cacO) {
            for (int i = 0; i < cacO.size(); i++) {
                if (i > 0) {
                    noiDung.append(',');
                }
                noiDung.append(escapeCsv(cacO.get(i)));
            }
            noiDung.append('\n');
        }

        @Override
        public void ketThucBang() {
            // CSV không có thẻ đóng bảng.
        }

        @Override
        public String ketThuc() {
            return noiDung.toString();
        }

        private String escapeCsv(String giaTri) {
            String value = giaTri == null ? "" : giaTri;
            boolean canBao = value.contains(",") || value.contains("\"")
                    || value.contains("\n") || value.contains("\r");
            if (!canBao) {
                return value;
            }
            return "\"" + value.replace("\"", "\"\"") + "\"";
        }
    }

    // Concrete Implementor: chuyển các thao tác thành HTML.
    static final class TrinhBayHtml implements BoTrinhBayBaoCao {
        private final StringBuilder noiDung = new StringBuilder();

        @Override
        public void batDau(String tieuDe) {
            noiDung.setLength(0);
            noiDung.append("<!doctype html><html><body><h1>")
                    .append(escapeHtml(tieuDe))
                    .append("</h1>");
        }

        @Override
        public void batDauBang(List<String> cacCot) {
            noiDung.append("<table><thead><tr>");
            for (String cot : cacCot) {
                noiDung.append("<th>")
                        .append(escapeHtml(cot))
                        .append("</th>");
            }
            noiDung.append("</tr></thead><tbody>");
        }

        @Override
        public void ghiDong(List<String> cacO) {
            noiDung.append("<tr>");
            for (String o : cacO) {
                noiDung.append("<td>")
                        .append(escapeHtml(o))
                        .append("</td>");
            }
            noiDung.append("</tr>");
        }

        @Override
        public void ketThucBang() {
            noiDung.append("</tbody></table>");
        }

        @Override
        public String ketThuc() {
            noiDung.append("</body></html>");
            return noiDung.toString();
        }

        private String escapeHtml(String value) {
            if (value == null) {
                return "";
            }
            return value.replace("&", "&amp;")
                    .replace("<", "&lt;")
                    .replace(">", "&gt;")
                    .replace("\"", "&quot;")
                    .replace("'", "&#39;");
        }
    }

    static final class DongDoanhThu {
        private final String ngay;
        private final String sanPham;
        private final long doanhThu;

        DongDoanhThu(String ngay, String sanPham, long doanhThu) {
            this.ngay = Objects.requireNonNull(ngay, "ngay");
            this.sanPham = Objects.requireNonNull(sanPham, "sanPham");
            this.doanhThu = doanhThu;
        }
    }

    // Abstraction: phối hợp nhiều thao tác để xuất một báo cáo hoàn chỉnh.
    static final class BaoCaoDoanhThu {
        private final BoTrinhBayBaoCao boTrinhBay;

        BaoCaoDoanhThu(BoTrinhBayBaoCao boTrinhBay) {
            this.boTrinhBay = Objects.requireNonNull(boTrinhBay, "boTrinhBay");
        }

        public String xuat(List<DongDoanhThu> duLieu) {
            Objects.requireNonNull(duLieu, "duLieu");

            boTrinhBay.batDau("Báo cáo doanh thu");
            boTrinhBay.batDauBang(List.of("Ngày", "Sản phẩm", "Doanh thu"));

            long tongDoanhThu = 0;
            for (DongDoanhThu dong : duLieu) {
                boTrinhBay.ghiDong(List.of(
                        dong.ngay,
                        dong.sanPham,
                        Long.toString(dong.doanhThu)));
                tongDoanhThu += dong.doanhThu;
            }

            boTrinhBay.ghiDong(List.of(
                    "", "Tổng doanh thu", Long.toString(tongDoanhThu)));
            boTrinhBay.ketThucBang();
            return boTrinhBay.ketThuc();
        }
    }

    public static void main(String[] args) {
        List<DongDoanhThu> duLieu = List.of(
                new DongDoanhThu("2026-12-01", "Sách", 120000),
                new DongDoanhThu("2026-12-02", "Bút", 30000));

        BaoCaoDoanhThu baoCaoCsv =
                new BaoCaoDoanhThu(new TrinhBayCsv());
        System.out.println(baoCaoCsv.xuat(duLieu));

        BaoCaoDoanhThu baoCaoHtml =
                new BaoCaoDoanhThu(new TrinhBayHtml());
        System.out.println(baoCaoHtml.xuat(duLieu));
    }
}
```

### Đọc luồng gọi trong mã

Client tạo `BaoCaoDoanhThu` với một Concrete Implementor rồi gọi `xuat(duLieu)`. Trong phương thức này, Abstraction kết hợp các thao tác theo trình tự:

- `batDau()` khởi tạo nội dung báo cáo.
- `batDauBang()` gửi cấu trúc các cột.
- `ghiDong()` được gọi nhiều lần cho dữ liệu và dòng tổng.
- `ketThucBang()` báo rằng phần dữ liệu bảng đã hoàn tất.
- `ketThuc()` hoàn tất định dạng và trả nội dung.

Với `TrinhBayCsv`, các lời gọi tạo một tiêu đề chú thích và các dòng CSV. Với `TrinhBayHtml`, cùng lời gọi tạo tiêu đề HTML, phần đầu bảng, các hàng và thẻ đóng. Quy trình tính tổng và thứ tự các phần không phải viết lại cho từng định dạng.

Ví dụ kết quả CSV có dạng:

```text
# Báo cáo doanh thu
Ngày,Sản phẩm,Doanh thu
2026-12-01,Sách,120000
2026-12-02,Bút,30000
,Tổng doanh thu,150000
```

Kết quả HTML có cùng dữ liệu nhưng được biểu diễn bằng các phần tử `<h1>`, `<table>`, `<tr>`, `<th>` và `<td>`. Implementor chịu trách nhiệm escape ký tự đặc biệt phù hợp với định dạng của nó.

## Điều gì thuộc về Abstraction và điều gì thuộc về Implementor?

Để luồng cộng tác rõ ràng, cần phân chia trách nhiệm theo ý nghĩa của từng quyết định.

| Quyết định hoặc công việc | Phía nên chịu trách nhiệm | Lý do |
|---|---|---|
| Báo cáo gồm những phần nào | Abstraction | Đây là cấu trúc nghiệp vụ của báo cáo. |
| Thứ tự tiêu đề, bảng, dữ liệu và tổng kết | Abstraction | Đây là quy trình tạo hành vi cấp cao. |
| Dữ liệu nào được đưa vào từng dòng | Abstraction | Abstraction hiểu mô hình dữ liệu và quy tắc nghiệp vụ. |
| Dùng dấu phẩy, dấu nháy hay thẻ HTML | Concrete Implementor | Đây là chi tiết của định dạng đầu ra. |
| Escape ký tự đặc biệt | Concrete Implementor | Quy tắc escape phụ thuộc định dạng. |
| Cách mở và đóng cấu trúc bảng | Concrete Implementor | CSV và HTML biểu diễn cấu trúc khác nhau. |

Nếu `BaoCaoDoanhThu` tự nối chuỗi HTML hoặc tự escape CSV, nó đã phụ thuộc vào Concrete Implementor. Nếu `TrinhBayHtml` tự tính tổng doanh thu hoặc tự quyết định báo cáo cần cột nào, logic nghiệp vụ lại bị đẩy xuống phía triển khai. Cả hai tình huống đều làm hai chiều thay đổi dính chặt vào nhau.

## Thêm thao tác hoặc thêm Concrete Implementor

Khi cần một định dạng mới, chẳng hạn Markdown, ta có thể tạo `TrinhBayMarkdown` thực hiện các thao tác của `BoTrinhBayBaoCao`. `BaoCaoDoanhThu` tiếp tục sử dụng cùng quy trình `xuat()` nếu hợp đồng hiện tại đã đủ khả năng biểu diễn báo cáo.

Khi nghiệp vụ cần thêm một thao tác trình bày chung, chẳng hạn `ghiChu(String noiDung)`, việc thay đổi interface Implementor sẽ ảnh hưởng đến mọi Concrete Implementor. Vì vậy, hãy chỉ thêm thao tác khi nó phản ánh một khả năng chung mà Abstraction thực sự cần. Sau khi mở rộng hợp đồng, cập nhật các lớp triển khai và kiểm tra lại thứ tự lời gọi.

Một quy trình có thể gọi nhiều thao tác Implementor, nhưng không nên biến interface thành một danh sách lệnh quá chi tiết hoặc chỉ phục vụ một định dạng. Mỗi thao tác nên có ý nghĩa ổn định đối với mọi Concrete Implementor. Nếu một thao tác chỉ có ý nghĩa với HTML, nó có thể không thuộc hợp đồng chung của Bridge.

## Quản lý trạng thái và lỗi trong chuỗi lời gọi

Các Implementor trong ví dụ giữ `StringBuilder`, nên chúng có trạng thái trong suốt một phiên xuất. `batDau()` đặt lại bộ đệm trước khi tạo báo cáo mới. Nếu một instance được dùng đồng thời bởi nhiều luồng, nội dung của các phiên có thể xen lẫn; khi đó nên tạo instance riêng cho mỗi lần xuất hoặc thiết kế Implementor an toàn luồng.

Trong hệ thống thực tế, các thao tác có thể ghi tệp, gọi dịch vụ từ xa hoặc mở tài nguyên. Nếu một lời gọi giữa chuỗi bị lỗi, quy trình cần xác định cách hủy hoặc dọn dẹp phiên đang mở. Có thể mở rộng hợp đồng bằng thao tác `huy()` hoặc dùng một đối tượng phiên có `close()` để đảm bảo tài nguyên được giải phóng. Không nên giả định rằng `ketThuc()` luôn được gọi nếu một thao tác trước đó ném ngoại lệ.

Abstraction cũng cần xác định lỗi nào thuộc nghiệp vụ và lỗi nào thuộc hạ tầng. Ví dụ, dữ liệu doanh thu không hợp lệ có thể được kiểm tra trước khi bắt đầu xuất; lỗi ghi tệp hoặc lỗi mạng thường được Concrete Implementor báo lên để lớp gọi xử lý theo chính sách phù hợp.

## Lỗi thiết kế thường gặp

- **Để Client gọi từng thao tác trình bày:** client phải biết thứ tự bắt đầu, ghi dòng và kết thúc. Khi đó quy trình cấp cao bị phân tán khỏi Abstraction.
- **Để Concrete Implementor quyết định quy trình nghiệp vụ:** định dạng CSV hoặc HTML không nên tự quyết định cách tính tổng doanh thu.
- **Để Abstraction tạo chuỗi theo định dạng cụ thể:** nối trực tiếp thẻ HTML hoặc dấu phân cách CSV làm Abstraction phụ thuộc vào một cách triển khai.
- **Hợp đồng quá đặc thù:** interface chứa thao tác chỉ một Concrete Implementor hiểu được sẽ khiến các triển khai khác phải tạo hành vi giả hoặc ném ngoại lệ không cần thiết.
- **Bỏ qua vòng đời của phiên:** không xác định cách kết thúc hoặc hủy khi chuỗi thao tác thất bại có thể làm rò rỉ tài nguyên hoặc để lại đầu ra dở dang.

## Ghi nhớ

Trong Bridge, Abstraction có thể biến nhiều thao tác Implementor thành một hành vi cấp cao có ý nghĩa với client. Abstraction quyết định quy trình và dữ liệu nghiệp vụ; Implementor định nghĩa hợp đồng cho các thao tác; Concrete Implementor chuyển từng thao tác thành cách thực hiện cụ thể. Khi ranh giới này rõ ràng, cùng một quy trình nghiệp vụ có thể dùng nhiều cách triển khai mà không cần nhân đôi luồng xử lý.
