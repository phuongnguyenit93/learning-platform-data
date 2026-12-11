# Mô tả trình tự tương tác bằng sơ đồ sequence

Sơ đồ sequence (sequence diagram) mô tả các đối tượng gửi thông điệp cho nhau theo thời gian. Với Bridge, sơ đồ giúp nhìn rõ client gọi abstraction, abstraction chuẩn bị dữ liệu hoặc áp dụng quy tắc nghiệp vụ, rồi ủy quyền cho implementation thông qua interface. Concrete implementor được chọn khi lắp ráp đối tượng sẽ nhận lời gọi và thực hiện công việc cụ thể.

Trong module `SOFTWARE_DESIGN_DESIGN_PATTERN_STRUCTURAL_BRIDGE`, Bridge tách abstraction và implementation thành hai chiều biến thể độc lập bằng composition. Sơ đồ sequence làm rõ **luồng cộng tác lúc chạy**: ai gọi ai, gọi phương thức nào, nhánh nào được chọn và kết quả quay về đâu. Nó bổ sung cho sơ đồ lớp: sơ đồ lớp cho thấy cấu trúc và quan hệ, còn sequence cho thấy một kịch bản tương tác cụ thể.

## Đọc các thành phần của sơ đồ sequence

Một sơ đồ sequence thường có các thành phần sau:

| Thành phần | Cách thể hiện | Ý nghĩa |
|---|---|---|
| Participant | Tên đối tượng ở đầu sơ đồ | Một đối tượng hoặc vai trò tham gia kịch bản. |
| Lifeline | Đường nét đứt đi xuống | Khoảng thời gian participant tồn tại trong kịch bản. |
| Activation | Hình chữ nhật hẹp trên lifeline | Khoảng thời gian đối tượng đang thực thi một thao tác. |
| Message | Mũi tên ngang | Lời gọi phương thức hoặc thông điệp giữa các participant. |
| Return message | Mũi tên nét đứt quay lại | Giá trị trả về hoặc việc hoàn tất lời gọi. |
| Combined fragment | Khung `alt`, `opt`, `loop`... | Biểu diễn điều kiện, thao tác tùy chọn hoặc lặp. |

Thời gian thường được đọc từ trên xuống dưới. Các participant được đặt theo chiều ngang; vị trí trái hay phải không biểu thị cấp bậc hoặc mức quan trọng. Một lời gọi đồng bộ giữ luồng gọi chờ cho đến khi thao tác được thực hiện xong hoặc ném ngoại lệ. Trong Mermaid, `->>` thường biểu diễn lời gọi và `-->>` biểu diễn phản hồi nét đứt.

## Xác định participant theo vai trò Bridge

Xét một hệ thống xuất báo cáo doanh thu. Nội dung báo cáo có thể được kết xuất thành CSV hoặc HTML. Các participant trong kịch bản gồm:

| Participant | Vai trò Bridge | Việc cần thể hiện |
|---|---|---|
| `Client` | Client | Gọi `xuat()` trên đối tượng báo cáo. |
| `baoCao: BaoCao` | Abstraction; đối tượng thực tế là `BaoCaoDoanhThu` | Tạo dữ liệu nghiệp vụ rồi ủy quyền kết xuất. |
| `ketXuat: BoKetXuat` | Implementor reference | Tham chiếu đến đối tượng kết xuất cụ thể qua interface. |
| `KetXuatCsv` hoặc `KetXuatHtml` | Concrete Implementor | Chuyển dữ liệu trung gian thành định dạng đầu ra tương ứng. |

Lưu ý rằng `BoKetXuat` là interface, không phải một đối tượng trung gian mà lời gọi phải đi qua thêm một bước. Trong sơ đồ, lifeline `ketXuat: BoKetXuat` đại diện cho đối tượng thực tế đang được giữ bằng tham chiếu có kiểu interface. Khi chạy với `KetXuatCsv`, Java dispatch trực tiếp đến `KetXuatCsv.ketXuat(...)`; khi chạy với `KetXuatHtml`, lời gọi đến `KetXuatHtml.ketXuat(...)`.

## Ví dụ Java dùng để lập sơ đồ

Đầu tiên, mô hình dữ liệu chung và interface kết xuất được định nghĩa độc lập với từng loại báo cáo và định dạng:

```java
import java.util.List;
import java.util.Objects;

record DuLieuBaoCao(
        String tieuDe,
        List<String> cot,
        List<List<String>> dong) {
}

interface BoKetXuat {
    String ketXuat(DuLieuBaoCao duLieu);
}
```

Abstraction giữ một `BoKetXuat` và ủy quyền sau khi refined abstraction tạo dữ liệu:

```java
abstract class BaoCao {
    private final BoKetXuat boKetXuat;

    protected BaoCao(BoKetXuat boKetXuat) {
        this.boKetXuat = Objects.requireNonNull(boKetXuat);
    }

    protected abstract DuLieuBaoCao taoDuLieu();

    public final String xuat() {
        DuLieuBaoCao duLieu = taoDuLieu();
        return boKetXuat.ketXuat(duLieu);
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
```

Hai concrete implementor cùng nhận `DuLieuBaoCao` nhưng tạo kết quả theo định dạng riêng:

```java
final class KetXuatCsv implements BoKetXuat {
    @Override
    public String ketXuat(DuLieuBaoCao duLieu) {
        StringBuilder result = new StringBuilder();
        result.append(duLieu.tieuDe()).append('\n');
        result.append(String.join(",", duLieu.cot())).append('\n');
        for (List<String> dong : duLieu.dong()) {
            result.append(String.join(",", dong)).append('\n');
        }
        return result.toString();
    }
}

final class KetXuatHtml implements BoKetXuat {
    @Override
    public String ketXuat(DuLieuBaoCao duLieu) {
        StringBuilder result = new StringBuilder("<table><thead><tr>");
        for (String cot : duLieu.cot()) {
            result.append("<th>").append(cot).append("</th>");
        }
        result.append("</tr></thead><tbody>");
        for (List<String> dong : duLieu.dong()) {
            result.append("<tr>");
            for (String o : dong) {
                result.append("<td>").append(o).append("</td>");
            }
            result.append("</tr>");
        }
        return result.append("</tbody></table>").toString();
    }
}
```

Client hoặc composition root chọn implementation và truyền vào abstraction:

```java
BoKetXuat csv = new KetXuatCsv();
BaoCao baoCaoCsv = new BaoCaoDoanhThu(csv);
String ketQuaCsv = baoCaoCsv.xuat();

BoKetXuat html = new KetXuatHtml();
BaoCao baoCaoHtml = new BaoCaoDoanhThu(html);
String ketQuaHtml = baoCaoHtml.xuat();
```

Mỗi đối tượng `BaoCaoDoanhThu` giữ một tham chiếu `BoKetXuat` đã được chọn từ trước. Khi client gọi `xuat()`, abstraction không cần biết lớp kết xuất cụ thể; nó chỉ gọi hợp đồng.

Ví dụ rút gọn tập trung vào trình tự Bridge. Khi dùng trong ứng dụng thật, cần xử lý escaping cho CSV và mã hóa dữ liệu khi sinh HTML để tránh lỗi định dạng hoặc lỗ hổng chèn nội dung.

## Sơ đồ sequence cho một lần xuất CSV

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as baoCao: BaoCao
    participant K as ketXuat: BoKetXuat
    Note over A: Đối tượng runtime là BaoCaoDoanhThu
    Note over K: Đối tượng runtime là KetXuatCsv
    C->>A: xuat()
    activate A
    A->>A: taoDuLieu()
    Note right of A: Dynamic dispatch đến BaoCaoDoanhThu.taoDuLieu()
    A-->>A: DuLieuBaoCao
    A->>K: ketXuat(duLieu)
    activate K
    Note over K: Dynamic dispatch đến KetXuatCsv.ketXuat()
    K-->>A: chuoiCsv
    deactivate K
    A-->>C: chuoiCsv
    deactivate A
```

Đọc sơ đồ theo thứ tự từ trên xuống:

1. Client gọi `xuat()` trên abstraction.
2. Phương thức `BaoCao.xuat()` bắt đầu thực thi.
3. Abstraction gọi `taoDuLieu()`. Do đây là phương thức được override, dynamic dispatch chọn `BaoCaoDoanhThu.taoDuLieu()` trên cùng đối tượng báo cáo.
4. Dữ liệu `DuLieuBaoCao` được trả về bên trong lời gọi của abstraction.
5. Abstraction gọi `ketXuat(duLieu)` trên tham chiếu có kiểu `BoKetXuat`.
6. Đối tượng thực tế là `KetXuatCsv`, vì vậy Java thực thi `KetXuatCsv.ketXuat(...)`.
7. Chuỗi CSV trả về abstraction, sau đó `xuat()` trả kết quả cho client.

Lời gọi `taoDuLieu()` là self-message vì nó được thực hiện trên cùng đối tượng báo cáo; không nên vẽ `BaoCao` và `BaoCaoDoanhThu` thành hai đối tượng riêng trong kịch bản này. Tương tự, không cần thêm một lifeline `BoKetXuat` riêng nằm giữa abstraction và `KetXuatCsv`: interface chỉ là kiểu tham chiếu, không phải một đối tượng proxy trong ví dụ.

## Dùng `alt` để biểu diễn hai implementation có thể thay thế

Khi muốn so sánh hai cấu hình, dùng combined fragment `alt`. Hai nhánh là các kịch bản loại trừ nhau: cùng một lời gọi từ abstraction được dispatch đến implementation đã được chọn trong cấu hình tương ứng.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as BaoCaoDoanhThu
    participant K as ketXuat: BoKetXuat
    C->>A: xuat()
    activate A
    A->>A: taoDuLieu()
    A-->>A: DuLieuBaoCao
    alt Cấu hình đã ghép KetXuatCsv
        A->>K: ketXuat(duLieu)
        Note over K: Runtime class: KetXuatCsv
        K-->>A: chuoiCsv
    else Cấu hình đã ghép KetXuatHtml
        A->>K: ketXuat(duLieu)
        Note over K: Runtime class: KetXuatHtml
        K-->>A: chuoiHtml
    end
    A-->>C: ketQua
    deactivate A
```

Điều kiện trong `alt` mô tả hai cấu hình hoặc hai lần chạy khác nhau. Nó không có nghĩa là `BaoCao.xuat()` phải kiểm tra `if (boKetXuat instanceof KetXuatCsv)` rồi tự chọn cách gọi. Việc chọn implementation diễn ra tại composition root; abstraction chỉ gọi `BoKetXuat.ketXuat(...)`.

## Dùng các fragment khác khi kịch bản cần thiết

Ngoài `alt`, sequence diagram còn có một số fragment hữu ích:

| Fragment | Ý nghĩa | Ví dụ trong hệ thống Bridge |
|---|---|---|
| `opt` | Một đoạn chỉ chạy khi điều kiện đúng. | Ghi audit log sau khi kết xuất nếu cấu hình bật audit. |
| `loop` | Một đoạn được lặp theo điều kiện hoặc số lần. | Concrete implementor ghi từng dòng dữ liệu vào file. |
| `break` | Dừng phần tương tác còn lại khi điều kiện xảy ra. | Hủy xuất báo cáo khi dữ liệu đầu vào không hợp lệ. |
| `par` | Các đoạn tương tác có thể diễn ra song song. | Gửi cùng một sự kiện hoàn tất đến hai kênh độc lập nếu thiết kế yêu cầu. |

Chỉ thêm fragment khi nó mô tả hành vi thực tế của kịch bản. Không dùng `par` chỉ vì hai lớp khác nhau; việc có hai implementation hoặc hai participant không tự động có nghĩa là chương trình chạy song song.

## Biểu diễn lỗi và đường trả về

Một lời gọi implementation có thể hoàn tất bình thường hoặc ném ngoại lệ. Có thể dùng `alt` để làm rõ hai đường đi:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as BaoCao
    participant K as ketXuat: BoKetXuat
    C->>A: xuat()
    activate A
    A->>K: ketXuat(duLieu)
    activate K
    alt Kết xuất thành công
        K-->>A: ketQua
        A-->>C: ketQua
    else Kết xuất thất bại
        K--x A: ném ExportException
        A--x C: ngoại lệ lan truyền
    end
    deactivate K
    deactivate A
```

Mũi tên có dấu `x` trong Mermaid biểu diễn thông điệp kết thúc hoặc lỗi theo quy ước sơ đồ; ở đây nó minh họa ngoại lệ đi ngược ngăn xếp lời gọi. Trong Java, nếu `BaoCao.xuat()` không bắt ngoại lệ, ngoại lệ từ concrete implementor sẽ lan truyền về caller. Nếu abstraction bắt và chuyển đổi ngoại lệ, sơ đồ cần thêm bước xử lý đó trước khi trả lỗi cho client.

Return message có thể được lược bỏ khi kết quả đã rõ hoặc sơ đồ quá dày. Tuy nhiên, khi giải thích Bridge, nên thể hiện ít nhất một đường trả về để người đọc thấy abstraction nhận kết quả từ implementation rồi mới hoàn tất thao tác của client.

## Từ mã Java sang sequence diagram

Có thể lập sơ đồ theo quy trình sau:

1. **Chọn một kịch bản cụ thể.** Ví dụ: client xuất báo cáo doanh thu thành CSV. Một sequence diagram nên trả lời một câu hỏi tương tác rõ ràng, thay vì mô tả toàn bộ hệ thống.
2. **Tìm điểm bắt đầu.** Xác định phương thức mà client gọi, chẳng hạn `BaoCao.xuat()`.
3. **Liệt kê participant thực sự tham gia.** Ghi client, đối tượng abstraction và concrete implementation đang được ghép. Dùng tên biến hoặc vai trò kèm kiểu để người đọc hiểu tham chiếu.
4. **Lần theo thân phương thức.** Với từng lời gọi, tìm receiver, tên phương thức và đối tượng runtime. Chú ý lời gọi self-message và phương thức được override.
5. **Thêm phản hồi.** Ghi giá trị trả về hoặc ngoại lệ ở các ranh giới quan trọng.
6. **Thể hiện điều kiện và vòng lặp.** Dùng `alt`, `opt` hoặc `loop` khi có nhánh hoặc lặp thực sự trong mã.
7. **Đối chiếu lại với mã.** Mỗi thông điệp trong sơ đồ phải có lời gọi hoặc hành động tương ứng; mỗi nhánh phải có điều kiện có thể giải thích.

Khi mô tả nhiều cấu hình Bridge, hãy tạo các sơ đồ hoặc nhánh `alt` có điều kiện rõ ràng. Không gộp nhiều lần chạy thành một chuỗi tuần tự khiến người đọc hiểu nhầm rằng chương trình luôn gọi CSV rồi mới gọi HTML.

## Những lỗi thường gặp khi vẽ sequence cho Bridge

| Lỗi | Vì sao gây hiểu nhầm | Cách sửa |
|---|---|---|
| Vẽ interface như một đối tượng trung gian luôn nhận rồi chuyển tiếp lời gọi | Làm người đọc tưởng có thêm một lần ủy quyền ở runtime. | Dùng lifeline của đối tượng concrete được tham chiếu qua interface và ghi chú kiểu khai báo/runtime. |
| Vẽ `BaoCao` và `BaoCaoDoanhThu` như hai instance trong khi chỉ có một object | Nhầm quan hệ kế thừa với quan hệ giữa các participant. | Dùng một lifeline và ghi rõ runtime class; self-message biểu diễn lời gọi phương thức override trên cùng object. |
| Vẽ implementation gọi ngược abstraction mà mã không có | Tạo ra phụ thuộc ngược không tồn tại trong thiết kế. | Đối chiếu receiver của từng lời gọi với source code. |
| Không ghi điều kiện của `alt` | Người đọc không biết vì sao nhánh được chọn. | Ghi điều kiện như cấu hình đã ghép CSV hoặc HTML. |
| Vẽ hai concrete implementor chạy nối tiếp dù chỉ một được tiêm | Biến các cấu hình thay thế thành một kịch bản bắt buộc. | Dùng `alt` hoặc hai sơ đồ riêng cho hai lần chạy. |
| Dùng sequence diagram để thay thế hoàn toàn class diagram | Không thấy rõ quan hệ kế thừa và interface realization của Bridge. | Dùng class diagram cho cấu trúc, sequence diagram cho trình tự tương tác. |

## Checklist rà soát sơ đồ

Trước khi đưa sơ đồ sequence vào tài liệu hoặc review, hãy kiểm tra:

- Client bắt đầu bằng một phương thức thuộc abstraction phù hợp.
- Abstraction gọi qua interface implementation đã được tiêm vào.
- Concrete implementor trên lifeline khớp với đối tượng runtime trong kịch bản.
- Refined abstraction và concrete implementor được phân biệt đúng vai trò.
- Các self-message phản ánh lời gọi trên cùng đối tượng, không tạo instance giả.
- Nhánh `alt` có điều kiện loại trừ và có thể kiểm chứng.
- Giá trị trả về hoặc ngoại lệ được mô tả ở những điểm quan trọng.
- Sơ đồ không thêm participant hay thông điệp không tồn tại trong mã.

Một sequence diagram tốt giúp người đọc lần theo một kịch bản Bridge mà không phải đoán. Họ có thể thấy client khởi đầu ở đâu, abstraction điều phối công việc thế nào, interface cho phép thay thế concrete implementor ra sao và kết quả quay lại client theo đường nào.
