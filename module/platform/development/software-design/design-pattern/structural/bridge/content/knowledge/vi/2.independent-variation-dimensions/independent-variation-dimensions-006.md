# Tìm phần ổn định, phần thay đổi và các điểm phụ thuộc chéo

Khi áp dụng Bridge, bước khó nhất thường là nhận ra **hai chiều biến thể thực sự** trong yêu cầu. Nếu tách sai, ta có thể tạo thêm interface nhưng vẫn giữ nguyên sự phụ thuộc giữa các phần. Cần phân tích phần nào giữ vai trò ổn định, phần nào có nhiều khả năng thay đổi và nơi nào đang buộc hai chiều phải biết chi tiết của nhau.

Trong module `SOFTWARE_DESIGN_DESIGN_PATTERN_STRUCTURAL_BRIDGE`, Bridge dùng composition để nối abstraction với một interface implementation. Mục tiêu là để hai chiều biến thể có thể phát triển độc lập và tránh tạo lớp con cho từng tổ hợp kế thừa. Vì vậy, phân tích trước khi refactor quan trọng không kém việc viết các lớp Bridge.

## Bắt đầu từ các lý do thay đổi

Xét một hệ thống xuất báo cáo. Người dùng có thể yêu cầu hai loại báo cáo: doanh thu và tồn kho. Hệ thống cũng cần xuất ra nhiều định dạng: CSV, HTML và PDF.

Hai câu hỏi dẫn đến hai trục biến thể:

1. **Báo cáo nói về điều gì?** Báo cáo doanh thu tổng hợp giao dịch và doanh số; báo cáo tồn kho tổng hợp số lượng, vị trí và trạng thái hàng hóa. Đây là chiều nghiệp vụ.
2. **Kết quả được trình bày như thế nào?** CSV tạo văn bản phân tách cột; HTML tạo bảng để hiển thị trên trình duyệt; PDF tạo tài liệu để tải xuống hoặc in. Đây là chiều định dạng.

Nếu mã hóa mọi tổ hợp thành một lớp, ta có thể có `BaoCaoDoanhThuCsv`, `BaoCaoDoanhThuHtml`, `BaoCaoDoanhThuPdf`, `BaoCaoTonKhoCsv`... Với `n` loại báo cáo và `m` định dạng, số lớp tổ hợp có thể tăng theo `n × m`. Thêm một loại báo cáo sẽ kéo theo việc xem xét tất cả định dạng; thêm một định dạng sẽ kéo theo việc xem xét tất cả loại báo cáo.

Để quyết định có nên dùng Bridge, hãy ghi lại những thay đổi có khả năng xảy ra và nhóm chúng theo **lý do thay đổi**. Nếu các thay đổi thuộc hai nhóm khác nhau, do các yêu cầu hoặc nhóm phụ trách khác nhau thúc đẩy, đó là dấu hiệu có thể tồn tại hai chiều biến thể.

## Xác định phần ổn định

Phần ổn định là những quy tắc và hợp đồng mà các biến thể có thể dựa vào. “Ổn định” ở đây có nghĩa là ít thay đổi hơn trong phạm vi yêu cầu đang xét, không có nghĩa là bất biến mãi mãi.

Trong ví dụ báo cáo, có thể nhận diện các phần sau:

| Thành phần | Điều tương đối ổn định | Điều có thể thay đổi |
|---|---|---|
| Luồng xuất báo cáo | Client yêu cầu một báo cáo và nhận kết quả xuất. | Có thể bổ sung bước lưu trữ, ký số hoặc phân phối về sau. |
| Mô hình dữ liệu trung gian | Tiêu đề, cột và các dòng dữ liệu biểu diễn nội dung báo cáo. | Có thể cần mở rộng nếu xuất hiện loại nội dung mới như biểu đồ hoặc nhóm dữ liệu lồng nhau. |
| Hợp đồng định dạng | Một bộ kết xuất nhận dữ liệu báo cáo và tạo kết quả. | Có thể điều chỉnh nếu cần hỗ trợ luồng dữ liệu lớn, metadata hoặc tùy chọn định dạng. |
| Quy tắc nghiệp vụ | Cách tính doanh thu hoặc xác định lượng tồn kho. | Công thức và chính sách có thể thay đổi theo nghiệp vụ. |

Hợp đồng giữa abstraction và implementation cần đủ nhỏ và trung lập để cả hai phía sử dụng. Trong ví dụ này, `DuLieuBaoCao` là mô hình trung gian chứa tiêu đề, tên cột và các dòng dữ liệu; `BoKetXuat` là hợp đồng chuyển mô hình đó thành kết quả. Mô hình này không nên chứa lệnh riêng của HTML hay cấu trúc đối tượng riêng của một thư viện PDF.

Không nên gọi một phần là ổn định chỉ vì hiện tại nó ít được sửa. Hãy xem xét yêu cầu đã biết, lịch sử thay đổi nếu có, ranh giới trách nhiệm và khả năng xuất hiện biến thể mới. Một interface quá tổng quát có thể trở thành điểm thay đổi thường xuyên nếu nó gom nhiều nhu cầu không liên quan.

## Xác định hai chiều thay đổi

Sau khi nhận diện phần ổn định, hãy phân nhóm các biến thể theo trách nhiệm. Với hệ thống báo cáo:

| Chiều biến thể | Các ví dụ | Trách nhiệm chính |
|---|---|---|
| Abstraction – loại báo cáo | `BaoCaoDoanhThu`, `BaoCaoTonKho` | Lấy và tổ chức dữ liệu theo quy tắc nghiệp vụ. |
| Implementation – cách kết xuất | `KetXuatCsv`, `KetXuatHtml`, `KetXuatPdf` | Chuyển dữ liệu trung gian thành định dạng đầu ra. |

Mỗi chiều có thể được mở rộng riêng. Thêm `BaoCaoCongNo` là thêm một abstraction cụ thể. Thêm `KetXuatPdf` là thêm một implementation cụ thể. Một loại báo cáo có thể được ghép với bất kỳ bộ kết xuất nào tương thích hợp đồng.

Điều quan trọng là xác định ranh giới bằng trách nhiệm, không chỉ bằng tên lớp. Nếu `BaoCaoDoanhThu` chứa logic định dạng ngày theo cú pháp CSV, hoặc `KetXuatHtml` tự truy vấn cơ sở dữ liệu doanh thu, hai chiều vẫn đang phụ thuộc vào nhau dù đã có interface.

## Nhận diện các điểm phụ thuộc chéo

Phụ thuộc chéo xuất hiện khi một phía cần biết chi tiết nội bộ của phía kia để hoàn thành nhiệm vụ. Một vài dấu hiệu thường gặp:

- Lớp báo cáo tự tạo `PdfDocument`, `CsvWriter` hoặc đối tượng cụ thể của thư viện xuất file.
- Bộ kết xuất kiểm tra kiểu báo cáo bằng `instanceof`, `switch` hoặc chuỗi tên như `DOANH_THU`, `TON_KHO` rồi áp dụng quy tắc nghiệp vụ riêng.
- Mỗi tổ hợp báo cáo/định dạng có một lớp riêng, trong đó nhiều đoạn tính toán hoặc định dạng bị sao chép.
- Một thay đổi chỉ thuộc về định dạng lại buộc phải sửa các lớp báo cáo; hoặc thay đổi công thức nghiệp vụ buộc phải sửa tất cả bộ kết xuất.
- Constructor của lớp nghiệp vụ nhận nhiều dependency cụ thể chỉ để chọn cách xuất, khiến lớp đó biết quá nhiều về hạ tầng.

Ví dụ, đoạn mã sau tạo phụ thuộc trực tiếp giữa chiều nghiệp vụ và chiều định dạng:

```java
final class BaoCaoDoanhThu {
    String xuatPdf() {
        PdfDocument pdf = new PdfDocument();
        // Tự tính doanh thu rồi ghi từng phần tử vào PDF.
        return pdf.save();
    }

    String xuatCsv() {
        CsvWriter csv = new CsvWriter();
        // Lặp lại truy vấn và tính toán doanh thu cho CSV.
        return csv.write();
    }
}
```

Lớp này vừa chịu trách nhiệm về dữ liệu doanh thu vừa biết cách sử dụng hai thư viện định dạng. Khi thêm HTML, lớp lại phải có thêm một phương thức; khi quy tắc doanh thu thay đổi, logic có thể phải cập nhật ở nhiều nhánh xuất.

Một dạng phụ thuộc chéo khác nằm ở phía kết xuất:

```java
String ketXuat(BaoCao baoCao) {
    if (baoCao instanceof BaoCaoDoanhThu) {
        // Đọc các trường riêng của báo cáo doanh thu.
    } else if (baoCao instanceof BaoCaoTonKho) {
        // Đọc các trường riêng của báo cáo tồn kho.
    }
    // Tiếp tục rẽ nhánh theo định dạng...
}
```

Bộ kết xuất không còn làm việc với một hợp đồng dữ liệu chung; nó phải hiểu từng loại nghiệp vụ. Khi có thêm một loại báo cáo hoặc một định dạng, số nhánh kết hợp tiếp tục tăng.

## Thiết kế hướng phụ thuộc bằng Bridge

Sau khi tách trách nhiệm, cấu trúc phụ thuộc mong muốn có dạng:

```mermaid
classDiagram
    direction LR
    class BaoCao {
        -BoKetXuat boKetXuat
        +xuat()
        #taoDuLieu()
    }
    class BaoCaoDoanhThu
    class BaoCaoTonKho
    class BoKetXuat {
        <<interface>>
        +ketXuat(duLieu)
    }
    class KetXuatCsv
    class KetXuatHtml
    BaoCao <|-- BaoCaoDoanhThu
    BaoCao <|-- BaoCaoTonKho
    BaoCao o--> BoKetXuat : composition
    BoKetXuat <|.. KetXuatCsv
    BoKetXuat <|.. KetXuatHtml
```

Abstraction phụ thuộc vào hợp đồng `BoKetXuat`, không phụ thuộc trực tiếp vào `KetXuatCsv` hay `KetXuatHtml`. Các lớp kết xuất cũng chỉ nhận `DuLieuBaoCao`; chúng không cần biết dữ liệu đến từ báo cáo doanh thu hay tồn kho.

Sơ đồ phụ thuộc có thể đọc theo các quy tắc sau:

- `BaoCao` biết interface `BoKetXuat` để ủy quyền công việc kết xuất.
- `BaoCaoDoanhThu` và `BaoCaoTonKho` chuyên biệt hóa phần tạo dữ liệu nghiệp vụ.
- `KetXuatCsv`, `KetXuatHtml` thực hiện cùng hợp đồng và chỉ xử lý mô hình dữ liệu chung.
- Client hoặc composition root quyết định ghép loại báo cáo với bộ kết xuất cụ thể.

Bridge không loại bỏ mọi phụ thuộc. Abstraction vẫn cần biết hợp đồng implementation để gọi đúng thao tác. Điều cần tránh là phụ thuộc trực tiếp vào lớp cụ thể hoặc để hai chiều biến thể chứa quy tắc riêng của nhau.

## Ví dụ Java: đưa dữ liệu qua một hợp đồng trung lập

Ví dụ sau dùng `record`, có từ Java 16, để biểu diễn dữ liệu báo cáo. Mã minh họa trả kết quả dạng chuỗi để tập trung vào ranh giới thiết kế; implementation PDF thực tế có thể trả về `byte[]` hoặc ghi vào một output stream.

```java
import java.util.List;

record DuLieuBaoCao(
        String tieuDe,
        List<String> cot,
        List<List<String>> dong) {
}

interface BoKetXuat {
    String ketXuat(DuLieuBaoCao duLieu);
}

abstract class BaoCao {
    private final BoKetXuat boKetXuat;

    protected BaoCao(BoKetXuat boKetXuat) {
        this.boKetXuat = boKetXuat;
    }

    protected abstract DuLieuBaoCao taoDuLieu();

    public final String xuat() {
        return boKetXuat.ketXuat(taoDuLieu());
    }
}

final class BaoCaoDoanhThu extends BaoCao {
    BaoCaoDoanhThu(BoKetXuat boKetXuat) {
        super(boKetXuat);
    }

    @Override
    protected DuLieuBaoCao taoDuLieu() {
        return new DuLieuBaoCao(
                "Doanh thu",
                List.of("Tháng", "Doanh thu"),
                List.of(List.of("01/2026", "120000000")));
    }
}

final class BaoCaoTonKho extends BaoCao {
    BaoCaoTonKho(BoKetXuat boKetXuat) {
        super(boKetXuat);
    }

    @Override
    protected DuLieuBaoCao taoDuLieu() {
        return new DuLieuBaoCao(
                "Tồn kho",
                List.of("Mã hàng", "Số lượng"),
                List.of(List.of("SP-01", "35")));
    }
}

final class KetXuatCsv implements BoKetXuat {
    @Override
    public String ketXuat(DuLieuBaoCao duLieu) {
        StringBuilder ketQua = new StringBuilder();
        ketQua.append(duLieu.tieuDe()).append('\n');
        ketQua.append(String.join(",", duLieu.cot())).append('\n');
        for (List<String> dong : duLieu.dong()) {
            ketQua.append(String.join(",", dong)).append('\n');
        }
        return ketQua.toString();
    }
}

final class KetXuatHtml implements BoKetXuat {
    @Override
    public String ketXuat(DuLieuBaoCao duLieu) {
        StringBuilder html = new StringBuilder("<table><thead><tr>");
        for (String cot : duLieu.cot()) {
            html.append("<th>").append(cot).append("</th>");
        }
        html.append("</tr></thead><tbody>");
        for (List<String> dong : duLieu.dong()) {
            html.append("<tr>");
            for (String o : dong) {
                html.append("<td>").append(o).append("</td>");
            }
            html.append("</tr>");
        }
        return html.append("</tbody></table>").toString();
    }
}
```

Client có thể ghép độc lập hai chiều:

```java
BaoCao doanhThuCsv = new BaoCaoDoanhThu(new KetXuatCsv());
BaoCao doanhThuHtml = new BaoCaoDoanhThu(new KetXuatHtml());
BaoCao tonKhoCsv = new BaoCaoTonKho(new KetXuatCsv());

System.out.println(doanhThuCsv.xuat());
System.out.println(doanhThuHtml.xuat());
System.out.println(tonKhoCsv.xuat());
```

Khi thêm `BaoCaoCongNo`, lớp mới chỉ cần tạo dữ liệu theo hợp đồng trung gian. Khi thêm `KetXuatPdf`, implementation mới chỉ cần xử lý `DuLieuBaoCao`. Client chọn cách ghép phù hợp ở nơi khởi tạo đối tượng.

Trong ứng dụng thật, cần mã hóa an toàn cho CSV/HTML, xử lý giá trị rỗng, định dạng số và ngày, cũng như giới hạn kích thước dữ liệu. Những chi tiết đó thuộc trách nhiệm của bộ kết xuất hoặc mô hình dữ liệu đã thống nhất; không nên khiến lớp báo cáo biết thư viện cụ thể.

## Refactor mã hiện có theo từng bước

Khi chuyển một thiết kế đang có nhiều lớp tổ hợp sang Bridge, có thể tiến hành theo trình tự:

1. **Liệt kê các tổ hợp hiện có.** Ghi lại loại nghiệp vụ, định dạng và các lớp đang kết hợp chúng. Đánh dấu đoạn mã trùng lặp và các điều kiện phân nhánh.
2. **Nhóm thay đổi theo lý do.** Tách quy tắc nghiệp vụ khỏi chi tiết trình bày, giao thức hoặc thư viện hạ tầng.
3. **Tìm dữ liệu chung giữa hai phía.** Tạo mô hình trung gian chỉ chứa thông tin mà implementation cần để hoàn thành nhiệm vụ.
4. **Định nghĩa interface implementation.** Đặt hợp đồng tại ranh giới ổn định; dùng kiểu dữ liệu trung lập và xác định rõ lỗi, kết quả, tài nguyên cần đóng.
5. **Trích xuất các concrete implementor.** Di chuyển logic CSV, HTML, PDF hoặc từng phương thức thực thi sang các lớp riêng.
6. **Tạo abstraction và tiêm implementation.** Chuyển logic nghiệp vụ vào các refined abstraction; truyền implementation qua constructor hoặc factory.
7. **Di chuyển điểm ghép về composition root.** Client hoặc cấu hình chịu trách nhiệm chọn loại nghiệp vụ và implementation cụ thể.
8. **Kiểm tra lại các phụ thuộc chéo.** Tìm tham chiếu ngược, `instanceof`, `switch` theo loại báo cáo trong bộ kết xuất và thư viện định dạng trong lớp nghiệp vụ.

Không cần refactor tất cả trong một lần. Có thể chuyển một loại báo cáo và một định dạng trước, xác nhận hành vi đầu ra rồi mở rộng dần. Trong quá trình chuyển đổi, so sánh kết quả cũ và mới để bảo đảm quy tắc nghiệp vụ không bị thay đổi ngoài ý muốn.

## Kiểm tra xem hai chiều đã độc lập chưa

Sau khi thiết kế, hãy thử đặt ra một số thay đổi giả định và xác định lớp nào phải sửa:

| Thay đổi | Nơi dự kiến thay đổi | Dấu hiệu phụ thuộc chéo cần xem lại |
|---|---|---|
| Thêm loại báo cáo công nợ | Thêm refined abstraction tạo dữ liệu công nợ. | Phải sửa từng `KetXuat...` để kiểm tra kiểu `BaoCaoCongNo`. |
| Thêm định dạng PDF | Thêm concrete implementor PDF. | Phải thêm `xuatPdf()` vào mọi lớp báo cáo. |
| Thay công thức tính doanh thu | Lớp hoặc dịch vụ nghiệp vụ của báo cáo doanh thu. | Phải sửa CSV, HTML và PDF dù mô hình dữ liệu không đổi. |
| Thay thư viện tạo PDF | Implementation PDF hoặc cấu hình phụ thuộc. | Lớp `BaoCaoDoanhThu` phải import thư viện PDF. |

Có thể dùng thêm các câu hỏi sau trong review:

- Một concrete implementor có cần biết tên hoặc kiểu của refined abstraction cụ thể không?
- Một refined abstraction có gọi constructor hoặc phương thức riêng của concrete implementor không?
- Interface có chứa nhiều phương thức chỉ một vài implementation hiểu được không?
- Mô hình trung gian có mang dữ liệu đặc thù của một định dạng sang tất cả phía nghiệp vụ không?
- Khi thêm một biến thể ở một trục, có phải sửa hàng loạt lớp ở trục còn lại không?

Nếu câu trả lời cho các câu hỏi này cho thấy sự ràng buộc, hãy xem lại ranh giới interface và mô hình trung gian. Đừng cố ép mọi định dạng vào một hợp đồng quá lớn: nếu một khả năng thực sự chỉ áp dụng cho một nhóm implementation, có thể cần một interface năng lực riêng hoặc một bước chuyển đổi rõ ràng.

## Khi nào chưa cần Bridge?

Không phải mọi cặp lựa chọn đều là hai chiều biến thể đáng tách. Nếu chỉ có một loại báo cáo và hai định dạng ít thay đổi, một interface kết xuất đơn giản có thể đã đủ. Nếu các định dạng chỉ là lựa chọn thuật toán bên trong cùng một nhiệm vụ và không cần một hệ phân cấp abstraction riêng, Strategy có thể phù hợp hơn.

Bridge có giá trị khi cả abstraction lẫn implementation đều có lý do mở rộng độc lập và việc kết hợp chúng bằng kế thừa đang tạo ra nhiều lớp hoặc phụ thuộc chéo. Khi xác định được hai trục, giữ phần nghiệp vụ trong abstraction, giữ chi tiết thực thi trong implementation và đặt một hợp đồng trung lập ở giữa, ta có thể thay đổi từng chiều mà không phải sửa toàn bộ tổ hợp.
