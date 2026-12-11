# Đánh giá kết quả refactor bằng số điểm sửa đổi và mức giảm mã lặp

Refactor từ kế thừa ghép cặp sang Bridge chỉ có ý nghĩa khi cấu trúc mới làm cho những thay đổi dự kiến trở nên cục bộ hơn và giảm phần mã phải duy trì lặp lại. Sơ đồ lớp ít hơn hoặc có thêm interface chưa đủ để kết luận refactor thành công. Cần đo cùng một loại thay đổi trước và sau refactor, xác định rõ phạm vi đo, rồi kiểm tra xem số điểm phải sửa và lượng mã trùng lặp có thực sự giảm hay không.

Bài học này dùng hệ thống xuất báo cáo với nhiều loại báo cáo và nhiều định dạng đầu ra. Ta sẽ xác định hai chỉ số thực dụng: **điểm sửa đổi** (số file mã nguồn sản phẩm phải thêm hoặc sửa cho một yêu cầu cụ thể) và **tỷ lệ mã lặp** (số dòng nằm trong các khối trùng lặp so với tổng số dòng trong phạm vi đo). Sau đó, ta so sánh một thiết kế kế thừa ghép cặp với thiết kế Bridge, tính toán kết quả minh họa và xem các giới hạn của phép đo.

## 1. Bắt đầu bằng cùng một tập yêu cầu

Giả sử hệ thống cần xuất bốn loại báo cáo:

- `SalesReport`: báo cáo doanh thu.
- `IncidentReport`: báo cáo sự cố.
- `InventoryReport`: báo cáo tồn kho.
- `CustomerReport`: báo cáo khách hàng.

Mỗi báo cáo có thể xuất thành ba định dạng:

- HTML để hiển thị trên web.
- Markdown để lưu trong kho tài liệu.
- PDF để phân phối hoặc lưu trữ.

Hai chiều biến thể có lý do thay đổi riêng:

| Chiều | Biến thể | Trách nhiệm |
|---|---|---|
| Abstraction | Loại báo cáo | Cung cấp dữ liệu và quy tắc nghiệp vụ của báo cáo. |
| Implementor | Định dạng kết xuất | Chuyển dữ liệu báo cáo thành HTML, Markdown hoặc PDF. |

Nếu ghép hai chiều bằng kế thừa, hệ thống có thể có các lớp như `SalesHtmlReport`, `SalesMarkdownReport`, `SalesPdfReport`, `IncidentHtmlReport` và tiếp tục cho mọi tổ hợp. Với bốn loại báo cáo và ba định dạng, có thể cần 4 × 3 = 12 lớp kết hợp.

```mermaid
flowchart TD
    R[4 loại báo cáo] --> C[12 lớp kết hợp]
    F[3 định dạng] --> C
    C --> M[Logic nghiệp vụ và logic định dạng cùng nằm trong lớp]
    M --> E[Thay đổi một định dạng có thể chạm nhiều lớp]
```

Sau refactor, Bridge giữ hai hệ phân cấp độc lập. `Report` là abstraction, các loại báo cáo là refined abstraction; `ReportRenderer` là implementor, còn HTML/Markdown/PDF renderer là concrete implementor. Composition nối mỗi báo cáo với renderer được chọn.

## 2. Định nghĩa điểm sửa đổi trước khi đo

Một phép đo chỉ hữu ích khi người khác có thể lặp lại. Trong bài này, ta dùng đơn vị **file mã nguồn sản phẩm**:

> Một điểm sửa đổi là một file mã nguồn sản phẩm được thêm hoặc thay đổi để hoàn thành một yêu cầu. Một file chỉ được tính một lần trong cùng một yêu cầu, dù có nhiều dòng thay đổi.

Khi đo, hãy giữ các quy tắc nhất quán:

1. Xác định một yêu cầu thay đổi cụ thể, ví dụ “thêm định dạng CSV cho cả bốn loại báo cáo”.
2. Chỉ tính file mã nguồn sản phẩm cần thêm hoặc sửa để hoàn thành yêu cầu.
3. Tính file cấu hình hoặc registry nếu nó là mã nguồn có trách nhiệm đăng ký implementation.
4. Ghi riêng số file test phải thêm hoặc sửa; không trộn chúng vào chỉ số production code.
5. Không tính file sinh tự động, file build hoặc thay đổi định dạng không liên quan.
6. Dùng cùng đơn vị và cùng quy tắc ở cả thiết kế trước và sau refactor.

Ta có thể biểu diễn chỉ số như sau:

\[
P = N_{\text{file thêm}} + N_{\text{file sửa}}
\]

Nếu một yêu cầu cần thêm bốn lớp trong bốn file mới, thì `P = 4`. Nếu cần thêm một renderer và sửa một file registry, thì `P = 2`. Đây là số điểm sửa đổi, không phải số dòng thay đổi hay số giờ làm việc.

### Vì sao phải ghi rõ đơn vị?

Đếm class, method, file và dòng code sẽ cho kết quả khác nhau. Một dự án có thể đặt mười lớp trong một file, trong khi dự án khác dùng một file cho mỗi lớp. Nếu đếm class ở một phía và file ở phía còn lại, phép so sánh không còn công bằng.

Đơn vị file phù hợp để đánh giá phạm vi thay đổi trong ví dụ này. Với repository có module hoặc package là ranh giới triển khai chính, nhóm có thể chọn module hoặc package thay thế, miễn là giữ nguyên cách đếm qua các lần đo và ghi lại quy tắc.

## 3. Đo số điểm sửa đổi trước và sau Bridge

Xét hai yêu cầu mở rộng độc lập.

### Yêu cầu A: thêm định dạng CSV

Với thiết kế kế thừa ghép cặp, mỗi loại báo cáo cần một lớp CSV riêng:

- `SalesCsvReport`
- `IncidentCsvReport`
- `InventoryCsvReport`
- `CustomerCsvReport`

Nếu mỗi lớp nằm trong một file, ta có bốn file mã nguồn mới. Do đó `P_before = 4`.

Với Bridge, ta thêm một `CsvReportRenderer` và đăng ký renderer trong factory/registry. Ta có một file renderer mới và một file registry được sửa: `P_after = 2`.

### Yêu cầu B: thêm loại báo cáo nhà cung cấp

Với thiết kế kế thừa ghép cặp, cần tạo ba lớp cho ba định dạng:

- `SupplierHtmlReport`
- `SupplierMarkdownReport`
- `SupplierPdfReport`

Vậy `P_before = 3`.

Với Bridge, ta thêm `SupplierReport` để cung cấp dữ liệu nghiệp vụ và đăng ký loại báo cáo nếu ứng dụng dùng registry tường minh. Khi đó `P_after = 2`. Nếu hệ thống tự phát hiện lớp hoặc không cần đăng ký, chỉ cần một file mới và `P_after = 1`.

| Yêu cầu | Kế thừa ghép cặp | Bridge với registry tường minh | Điểm sửa đổi giảm |
|---|---:|---:|---:|
| Thêm định dạng CSV cho 4 loại báo cáo | 4 file mới | 1 file renderer mới + 1 file registry sửa = 2 | 50% |
| Thêm loại báo cáo mới với 3 định dạng | 3 file lớp kết hợp mới | 1 file refined abstraction mới + 1 file registry sửa = 2 | 33,3% |

Công thức tính mức giảm:

\[
\text{Mức giảm P} = \frac{P_{\text{before}} - P_{\text{after}}}{P_{\text{before}}} \times 100\%
\]

Với yêu cầu thêm CSV:

\[
\frac{4-2}{4} \times 100\% = 50\%
\]

Với yêu cầu thêm loại báo cáo mới:

\[
\frac{3-2}{3} \times 100\% \approx 33{,}3\%
\]

Các con số này cho thấy Bridge giảm số file phải chạm trong hai kịch bản đã chọn. Chúng không chứng minh mọi thay đổi đều rẻ hơn. Nếu thêm một quy tắc nghiệp vụ buộc tất cả loại báo cáo thay đổi, số điểm sửa đổi của Bridge có thể cao hơn hoặc tương đương. Vì vậy, hãy đo nhiều kịch bản đại diện cho hai chiều thay đổi, không chọn duy nhất kịch bản có lợi cho thiết kế mới.

## 4. Đo mã lặp bằng cùng một quy tắc

Số điểm sửa đổi đo phạm vi file bị ảnh hưởng. Nó chưa cho biết bao nhiêu logic giống nhau đang được sao chép giữa các file. Để đánh giá mã lặp, trước hết cần định nghĩa khối trùng lặp.

Trong ví dụ minh họa, nhóm sử dụng một quy tắc clone detection cố định: nhận diện các khối có ít nhất sáu dòng lệnh tương tự sau khi bỏ qua khoảng trắng và tên biến cục bộ; chỉ tính phần bản sao vượt quá một bản gốc. Gọi:

- `D`: tổng số dòng nằm trong các bản sao trùng lặp, không tính bản gốc đầu tiên.
- `L`: tổng số dòng mã nguồn sản phẩm trong phạm vi đo.

Tỷ lệ mã lặp được tính bằng:

\[
\text{Duplication rate} = \frac{D}{L} \times 100\%
\]

Điều quan trọng là dùng cùng công cụ, cùng ngưỡng clone, cùng phạm vi thư mục và cùng cách xử lý file sinh tự động ở cả hai lần đo. Nếu thay ngưỡng phát hiện giữa chừng, kết quả trước và sau không thể so sánh trực tiếp.

### Ví dụ mã lặp trong thiết kế kế thừa

Các lớp `SalesHtmlReport` và `IncidentHtmlReport` có thể lặp cùng đoạn tạo tiêu đề và danh sách HTML:

```java
StringBuilder output = new StringBuilder("<article>");
output.append("<h1>").append(escape(title)).append("</h1>");
output.append("<ul>");
for (String item : sections) {
    output.append("<li>").append(escape(item)).append("</li>");
}
output.append("</ul></article>");
```

Mỗi lớp có thể thay đổi cách lấy dữ liệu, nhưng phần định dạng HTML là một trách nhiệm chung. Khi bốn loại báo cáo đều có ba định dạng, các vòng lặp, quy tắc escape và cấu trúc tài liệu có thể xuất hiện lặp lại trong nhiều lớp kết hợp.

### Sau khi chuyển phần định dạng sang implementor

Bridge đưa logic định dạng vào một concrete implementor:

```java
interface ReportRenderer {
    String render(ReportData data);
}

final class HtmlReportRenderer implements ReportRenderer {
    @Override
    public String render(ReportData data) {
        StringBuilder output = new StringBuilder("<article>");
        output.append("<h1>").append(escape(data.title())).append("</h1>");
        output.append("<ul>");
        for (String item : data.sections()) {
            output.append("<li>").append(escape(item)).append("</li>");
        }
        return output.append("</ul></article>").toString();
    }

    private String escape(String value) {
        return value.replace("&", "&amp;").replace("<", "&lt;");
    }
}
```

Các refined abstraction chỉ cung cấp dữ liệu báo cáo. Vòng lặp và quy tắc định dạng HTML được đặt tại một nơi, nên không cần sao chép cho từng loại báo cáo.

## 5. Tính mức giảm mã lặp trong một ví dụ đo

Giả sử nhóm đo cùng phạm vi production code trước và sau refactor bằng cùng cấu hình clone detector:

| Chỉ số | Trước refactor | Sau refactor |
|---|---:|---:|
| Tổng dòng mã trong phạm vi `L` | 480 | 360 |
| Dòng nằm trong bản sao trùng lặp `D` | 72 | 12 |
| Tỷ lệ mã lặp `D / L` | 15% | 3,3% |

Mức giảm số dòng lặp:

\[
\frac{72-12}{72} \times 100\% = 83{,}3\%
\]

Tỷ lệ mã lặp giảm từ 15% xuống khoảng 3,3%, tức giảm khoảng 11,7 điểm phần trăm. Đây là số liệu giả định để minh họa cách tính, không phải kết quả đo từ repository thực tế.

Không nên chỉ nhìn vào tỷ lệ phần trăm. Nếu tổng dòng mã thay đổi đáng kể, tỷ lệ có thể giảm dù số dòng lặp không giảm nhiều, hoặc tăng dù số dòng lặp tuyệt đối giảm. Hãy báo cáo đồng thời `L`, `D`, tỷ lệ `D/L` và mức giảm tuyệt đối để người đọc hiểu nguyên nhân.

## 6. Kết hợp hai chỉ số để đánh giá refactor

Hai chỉ số bổ sung cho nhau:

| Kết quả quan sát | Cách diễn giải |
|---|---|
| Điểm sửa đổi giảm, mã lặp giảm | Tín hiệu tốt: thay đổi cục bộ hơn và logic chung được tập trung. |
| Điểm sửa đổi giảm, mã lặp không đổi | Phạm vi thay đổi đã gọn hơn, nhưng phần lặp có thể nằm ở nơi khác hoặc không thuộc hai trục vừa tách. |
| Điểm sửa đổi không giảm, mã lặp giảm | Refactor có thể cải thiện khả năng bảo trì nội dung, nhưng việc mở rộng vẫn chạm nhiều file. Kiểm tra factory, cấu hình và ranh giới module. |
| Cả hai đều tăng | Cấu trúc mới có thể đã thêm abstraction không cần thiết, hoặc phạm vi đo chưa tương đương. Cần xem lại thiết kế và cách đo. |

Một bảng báo cáo nên ghi cả kịch bản thay đổi và số liệu tương ứng. Ví dụ:

| Kịch bản | `P_before` | `P_after` | `D_before` | `D_after` | Nhận xét |
|---|---:|---:|---:|---:|---|
| Thêm CSV | 4 | 2 | 72 | 12 | Ít file cần sửa hơn; mã định dạng lặp giảm. |
| Thêm loại báo cáo | 3 | 2 | 72 | 12 | Thêm một abstraction mới; không sao chép renderer theo từng định dạng. |

Trong báo cáo thật, `D_before` và `D_after` phải được đo lại cho từng snapshot tương ứng. Không sao chép cùng một số liệu vào nhiều hàng nếu phạm vi đo hoặc commit khác nhau. Bảng trên chỉ minh họa cách trình bày kết quả của một đợt refactor.

## 7. Tránh tối ưu chỉ số bằng cách dồn mọi thứ vào một file

Điểm sửa đổi theo file có thể bị làm đẹp một cách giả tạo. Ví dụ, nhóm có thể gom tất cả renderer và báo cáo vào một file lớn để giảm số file bị chạm. Số điểm sửa đổi có thể giảm, nhưng file đó trở thành điểm nóng, khó review và có nhiều lý do thay đổi.

Vì vậy, hãy đọc chỉ số cùng với cấu trúc và trách nhiệm:

- Một file renderer có nên chứa một định dạng kết xuất hay nhiều định dạng không liên quan?
- Factory có chỉ làm nhiệm vụ wiring hay đã chứa logic nghiệp vụ?
- Abstraction có còn tập trung vào hành vi cấp cao không?
- Implementor có thể được kiểm thử độc lập không?
- Một thay đổi ở định dạng CSV có buộc sửa logic của báo cáo doanh thu không?

Nếu một file thay đổi liên tục vì nhiều trục biến thể khác nhau, số điểm sửa đổi cấp file không phản ánh đầy đủ độ phức tạp. Có thể bổ sung chỉ số số class hoặc method thay đổi, nhưng phải báo cáo riêng và định nghĩa quy tắc đếm trước.

## 8. Những yếu tố cần kiểm soát để phép đo công bằng

### Giữ nguyên yêu cầu chức năng

Trước và sau refactor phải hỗ trợ cùng loại báo cáo, định dạng, quy tắc nghiệp vụ và hành vi lỗi. Nếu phiên bản Bridge bỏ một tính năng, mã ít hơn không có nghĩa là refactor tốt hơn.

### Giữ nguyên phạm vi mã

Chỉ so sánh cùng các package hoặc module liên quan đến chức năng xuất báo cáo. Không tính thêm thư viện, mã sinh tự động hoặc phần không liên quan ở một phía.

### Giữ nguyên quy tắc clone detection

Ghi lại công cụ, phiên bản, ngưỡng số dòng, loại clone và danh sách file được phân tích. Nếu nhóm thay công cụ hoặc ngưỡng, cần chạy lại cả snapshot trước và sau bằng cùng cấu hình mới.

### Đo các yêu cầu thay đổi độc lập

Ít nhất hãy đo một yêu cầu thuộc chiều abstraction và một yêu cầu thuộc chiều implementor. Bridge được thiết kế để hai chiều thay đổi độc lập; chỉ đo thêm định dạng sẽ chưa kiểm tra được tác động khi thêm loại báo cáo.

### Theo dõi kiểm thử riêng

Số file test thay đổi không nên bị ẩn trong số liệu production code. Hãy ghi riêng test mới, test được cập nhật và các kiểm tra hồi quy đã chạy. Một refactor có thể cần thêm test contract cho mỗi implementor; đây là chi phí có ích để bảo vệ hợp đồng.

## 9. Quy trình đánh giá trước và sau refactor

Có thể dùng quy trình sau cho một đợt refactor thực tế:

1. **Chụp baseline.** Ghi commit, phạm vi file, số lớp kết hợp, số dòng mã và kết quả clone detection trước refactor.
2. **Chọn kịch bản thay đổi đại diện.** Ví dụ thêm một định dạng, thêm một loại báo cáo và sửa quy tắc nghiệp vụ chung.
3. **Định nghĩa đơn vị đo.** Chọn file, class hoặc method làm đơn vị điểm sửa đổi; ghi rõ file test được tính riêng.
4. **Ghi lại các điểm sửa đổi.** Với từng kịch bản, liệt kê file được thêm và file được sửa ở thiết kế cũ và thiết kế mới.
5. **Chạy cùng clone detector.** Dùng cùng công cụ và cấu hình trên hai snapshot; ghi `L`, `D` và tỷ lệ mã lặp.
6. **Kiểm tra hành vi tương đương.** Chạy cùng bộ kiểm thử chức năng và kiểm thử contract của implementor.
7. **Phân tích kết quả.** Xác định phần giảm đến từ việc tách đúng trách nhiệm hay chỉ do chuyển mã sang file khác.
8. **Ghi nhận giới hạn.** Nêu rõ các yêu cầu chưa đo, phần mã ngoài phạm vi và chi phí mới như factory hoặc interface.

```mermaid
flowchart TD
    BASE[Baseline trước refactor] --> SCENARIOS[Chọn kịch bản thay đổi]
    SCENARIOS --> OLD[Đo P và D ở thiết kế cũ]
    SCENARIOS --> NEW[Refactor sang Bridge]
    NEW --> NEWMETRIC[Đo P và D ở thiết kế mới]
    OLD --> COMPARE[So sánh cùng đơn vị và phạm vi]
    NEWMETRIC --> COMPARE
    COMPARE --> TEST[Kiểm tra chức năng và contract]
    TEST --> REVIEW[Đánh giá trách nhiệm và giới hạn]
    REVIEW --> REPORT[Báo cáo kết quả có bằng chứng]
```

## 10. Mẫu ghi kết quả cho một đợt refactor

Khi báo cáo, nên lưu thông tin đủ để người khác lặp lại phép đo:

| Trường | Nội dung cần ghi |
|---|---|
| Baseline | Commit hoặc phiên bản trước refactor. |
| Refactored snapshot | Commit hoặc phiên bản sau refactor. |
| Scope | Package/module và loại file được tính. |
| Change scenario | Yêu cầu cụ thể được dùng để đo. |
| Edit-point unit | File, class hoặc method; định nghĩa chính xác. |
| `P_before` / `P_after` | Số điểm sửa đổi trước và sau. |
| Duplication tool/config | Công cụ, phiên bản, ngưỡng clone và quy tắc lọc. |
| `L_before`, `D_before` | Tổng dòng và dòng trùng lặp trước refactor. |
| `L_after`, `D_after` | Tổng dòng và dòng trùng lặp sau refactor. |
| Regression checks | Kiểm thử chức năng, contract và kết quả chạy. |
| Limitations | Những thay đổi hoặc package chưa được đo. |

Một kết luận có căn cứ sẽ nêu rõ kịch bản nào có ít điểm sửa đổi hơn, tỷ lệ mã lặp thay đổi bao nhiêu và kiểm thử nào xác nhận hành vi vẫn đúng. Tránh kết luận chung chung như “Bridge giảm độ phức tạp 50%” nếu con số 50% chỉ đến từ một kịch bản thêm định dạng.

## 11. Giới hạn của các chỉ số

Điểm sửa đổi và tỷ lệ mã lặp là chỉ số quan sát, không phải thước đo đầy đủ cho chất lượng thiết kế.

- **Điểm sửa đổi không đo độ khó của mỗi thay đổi.** Một file có thể chứa một dòng đăng ký đơn giản hoặc một thuật toán phức tạp.
- **Mã lặp không phải lúc nào cũng xấu.** Hai đoạn giống nhau có thể thuộc hai quy tắc nghiệp vụ khác nhau và cần tiến hóa riêng.
- **Tập trung mã không bảo đảm trách nhiệm đúng.** Một renderer khổng lồ có thể giảm clone nhưng trở thành nơi chứa nhiều chính sách không liên quan.
- **Ít lớp hơn không tự động tốt hơn.** Bridge thêm interface và quan hệ composition; chi phí cấu trúc cần được cân nhắc cùng lợi ích mở rộng.
- **Kịch bản thay đổi có thể thiên lệch.** Nếu chỉ đo thay định dạng, kết quả sẽ ưu tiên thiết kế có nhiều renderer; nếu chỉ đo quy tắc nghiệp vụ, kết quả có thể khác.

Vì vậy, hãy kết hợp số liệu với review trách nhiệm, kiểm thử, khả năng đọc mã và các yêu cầu thay đổi thực tế. Mục tiêu là giảm sự lan truyền thay đổi và mã lặp không có ý nghĩa, không phải đạt một con số đẹp bằng mọi giá.

## 12. Ghi nhớ

- Đo cùng một yêu cầu thay đổi trước và sau refactor, với phạm vi và đơn vị đếm được định nghĩa trước.
- Điểm sửa đổi có thể được tính bằng số file mã nguồn sản phẩm được thêm hoặc sửa; ghi riêng file test.
- Tỷ lệ mã lặp bằng số dòng thuộc các bản sao trùng lặp chia cho tổng dòng trong phạm vi đo; dùng cùng cấu hình clone detection.
- Đánh giá cả thay đổi ở chiều abstraction và implementor để kiểm tra đúng lợi ích của Bridge.
- Báo cáo số tuyệt đối cùng tỷ lệ phần trăm, tránh để thay đổi tổng LOC che khuất kết quả.
- Số liệu phải đi cùng kiểm thử hành vi, review trách nhiệm và giới hạn của phép đo; chúng hỗ trợ quyết định chứ không thay thế đánh giá thiết kế.
