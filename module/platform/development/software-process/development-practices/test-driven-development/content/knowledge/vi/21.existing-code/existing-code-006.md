# Dùng đầu ra mẫu cho hành vi phức tạp và quản lý rủi ro chấp nhận sai lệch

Khi tiếp nhận một hệ thống cũ, nhóm thường gặp những hàm tạo ra đầu ra lớn hoặc phức tạp: báo cáo nhiều trang, tài liệu PDF, JSON tổng hợp, nội dung email, kết quả tính toán nhiều bước hoặc dữ liệu được tạo từ một chuỗi quy tắc chưa được tài liệu hóa. Viết assertion cho từng trường hợp có thể tốn nhiều công sức, trong khi chưa hiểu hết hành vi hiện tại. Một cách tiếp cận hữu ích là lưu **đầu ra mẫu đã được xem xét** rồi so sánh kết quả mới với mẫu đó. Kỹ thuật này thường được gọi là *golden master*, *characterization test* hoặc *approval/snapshot testing*, tùy mục đích và công cụ.

Đầu ra mẫu giúp ghi nhận hành vi của mã nguồn có sẵn trước khi refactor. Khi thay đổi mã, test cho biết kết quả có khác với baseline hay không. Tuy nhiên, khác biệt không tự động có nghĩa là lỗi: có thể đó là thay đổi được yêu cầu, khác biệt vô hại do timestamp hoặc thứ tự dữ liệu, hoặc một lỗi mới. Ngược lại, đầu ra hiện tại cũng không mặc nhiên đúng chỉ vì hệ thống đã tạo ra nó lâu nay.

Vì vậy, giá trị của golden master nằm ở **khả năng làm lộ thay đổi để con người đánh giá**, không nằm ở việc chấp nhận mọi đầu ra mới. Trong TDD với mã nguồn có sẵn, hãy tạo baseline có chủ đích, kiểm tra tính ổn định, loại bỏ biến động không liên quan, review diff và chỉ cập nhật mẫu khi thay đổi đã được hiểu cùng phê duyệt.

## 1. Khi nào nên dùng đầu ra mẫu?

Đầu ra mẫu phù hợp khi kết quả có cấu trúc hoặc quy mô khiến việc viết assertion chi tiết trở nên khó đọc, nhưng vẫn có thể lưu và so sánh một cách đáng tin cậy.

Các tình huống thường gặp:

- Một báo cáo kế toán có nhiều dòng, nhóm, tổng phụ và định dạng.
- Một bộ chuyển đổi tạo JSON hoặc XML lớn từ mô hình miền.
- Một trình tạo tài liệu tạo nội dung HTML, Markdown hoặc văn bản nhiều phần.
- Một parser hoặc compiler tạo cây cú pháp, biểu diễn trung gian hoặc thông báo lỗi.
- Một thuật toán cũ có nhiều quy tắc tương tác nhưng chưa có đặc tả đầy đủ.
- Một API trả về payload phức tạp mà nhóm muốn bảo vệ khi refactor.
- Một luồng định dạng hoặc xuất dữ liệu có nhiều trường hợp tương tác khó liệt kê bằng assertion đơn lẻ.

Ví dụ, thay vì viết hàng chục assertion kiểm tra từng dòng báo cáo, test có thể so sánh toàn bộ nội dung với một file `monthly-report.expected.txt`. Khi một thay đổi làm lệch tổng tiền, thứ tự nhóm hoặc tiêu đề, diff sẽ cho thấy phần bị thay đổi.

Golden master ít phù hợp khi:

- Đầu ra rất nhỏ và assertion trực tiếp dễ hiểu hơn.
- Dữ liệu chứa quá nhiều giá trị ngẫu nhiên hoặc biến động không thể chuẩn hóa an toàn.
- Không có nguồn đáng tin cậy để xác nhận baseline đúng.
- Đầu ra chứa dữ liệu nhạy cảm không thể lưu trong repository.
- Mọi thay đổi nhỏ đều làm snapshot thay đổi nhưng không cung cấp thông tin hữu ích.
- Nhóm không có quy trình review và phê duyệt cập nhật mẫu.

Đừng dùng snapshot để thay thế toàn bộ unit test. Với quy tắc nhỏ, assertion có tên và giá trị mong đợi rõ thường dễ bảo trì hơn. Golden master là một lớp bảo vệ bổ sung cho đầu ra phức tạp hoặc hành vi chưa được hiểu đầy đủ.

## 2. Phân biệt characterization test và golden master

Hai khái niệm có liên quan nhưng nhấn mạnh mục tiêu khác nhau:

- **Characterization test** ghi nhận hành vi quan sát được của hệ thống hiện tại. Mục tiêu ban đầu là làm rõ hệ thống đang làm gì để có thể thay đổi an toàn.
- **Golden master test** lưu một đầu ra tham chiếu và so sánh đầu ra mới với nó. Mục tiêu là phát hiện bất kỳ sai khác nào so với baseline đã chọn.
- **Approval test** thường tạo diff để người review quyết định đầu ra mới có được chấp nhận và trở thành baseline hay không.
- **Snapshot test** là tên thường dùng trong nhiều framework để lưu một biểu diễn đầu ra theo test và kiểm tra nó có thay đổi không.

Trong thực tế, một test có thể thuộc nhiều nhóm trên. Điều quan trọng là nói rõ baseline đại diện cho điều gì: hành vi hiện tại, hợp đồng đã được xác nhận hay đầu ra đã được nghiệp vụ phê duyệt.

| Mục tiêu | Baseline lấy từ đâu? | Điều test chứng minh |
|---|---|---|
| Ghi nhận mã nguồn cũ | Đầu ra hiện tại sau khi được review | Refactor có làm thay đổi hành vi đã ghi nhận không? |
| Bảo vệ hợp đồng đã thống nhất | Ví dụ hoặc kết quả được chủ sở hữu yêu cầu xác nhận | Implementation có tiếp tục đáp ứng hợp đồng không? |
| Kiểm tra định dạng phức tạp | File tham chiếu được phê duyệt | Nội dung và cấu trúc có thay đổi ngoài dự kiến không? |
| Duyệt thay đổi có chủ đích | Baseline trước thay đổi và diff mới | Sai khác có đúng với yêu cầu và không gây hồi quy không? |

Không nên gọi một file vừa sinh tự động là “golden” nếu chưa có người xác nhận nó đúng. Baseline có thể chỉ là một ảnh chụp hành vi cũ và vẫn chứa bug.

## 3. Bắt đầu bằng một hành vi có thể tái hiện

Trước khi tạo baseline, hãy xác định đầu vào và điều kiện thực thi. Một test characterization tốt phải có khả năng chạy lặp lại và tạo cùng đầu ra trong cùng điều kiện.

Ví dụ, một báo cáo doanh số phụ thuộc vào:

- Danh sách đơn hàng và trạng thái của chúng.
- Khoảng ngày báo cáo.
- Múi giờ và locale.
- Quy tắc làm tròn tiền.
- Thứ tự sắp xếp và nhóm dữ liệu.
- Thời điểm tạo báo cáo.
- Mã người tạo hoặc thông tin môi trường.

Nếu test lấy dữ liệu từ database dùng chung, đồng hồ hệ thống hoặc API thật, output có thể thay đổi giữa các lần chạy. Khi đó, diff sẽ chứa cả biến động môi trường và thay đổi do refactor, khiến người review khó nhận ra điều quan trọng.

Hãy tạo fixture xác định: dữ liệu đầu vào cố định, thời điểm cố định, locale cố định và các phụ thuộc ngoài được điều khiển. Không cần mock mọi thứ; chỉ cô lập những nguồn biến động không thuộc hành vi đang kiểm tra.

## 4. Ví dụ characterization test cho báo cáo văn bản

Giả sử mã nguồn có sẵn tạo báo cáo từ một danh sách giao dịch:

```java
record Sale(String sku, int quantity, BigDecimal unitPrice) {}

final class SalesReport {
    String render(List<Sale> sales) {
        BigDecimal total = sales.stream()
            .map(sale -> sale.unitPrice()
                .multiply(BigDecimal.valueOf(sale.quantity())))
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        StringBuilder output = new StringBuilder();
        output.append("SALES REPORT\n");
        for (Sale sale : sales) {
            output.append(sale.sku())
                .append(" | ")
                .append(sale.quantity())
                .append(" | ")
                .append(sale.unitPrice().toPlainString())
                .append("\n");
        }
        output.append("TOTAL | ").append(total.toPlainString()).append("\n");
        return output.toString();
    }
}
```

Test có thể so sánh đầu ra với file tham chiếu:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

class SalesReportCharacterizationTest {

    @Test
    void preservesCurrentReportFormat() throws Exception {
        List<Sale> sales = List.of(
            new Sale("BOOK-01", 2, new BigDecimal("100.00")),
            new Sale("PEN-02", 3, new BigDecimal("10.00"))
        );

        String actual = new SalesReport().render(sales);
        String expected = Files.readString(
            Path.of("src/test/resources/golden/sales-report.txt"),
            StandardCharsets.UTF_8
        );

        assertEquals(expected, actual);
    }
}
```

File tham chiếu:

```text
SALES REPORT
BOOK-01 | 2 | 100.00
PEN-02 | 3 | 10.00
TOTAL | 230.00
```

Đường dẫn resource trong ví dụ minh họa cách tổ chức. Trong dự án đóng gói resource vào JAR, nên đọc bằng `getResourceAsStream` thay vì giả định resource luôn là file trên filesystem. File golden master chỉ được đọc; test không tự ghi đè nó khi chạy.

Test trên ghi nhận cả nội dung và thứ tự dòng. Nếu thứ tự giao dịch không thuộc hợp đồng, hãy chuẩn hóa thứ tự trước khi so sánh hoặc dùng assertion cấu trúc phù hợp. Đừng để snapshot vô tình biến một chi tiết triển khai không quan trọng thành hợp đồng lâu dài.

## 5. Đọc baseline từ classpath an toàn

Một helper có thể đọc file tham chiếu từ test resources:

```java
static String readGoldenFile(Class<?> testClass, String resourceName)
        throws IOException {
    try (var input = testClass.getResourceAsStream(resourceName)) {
        if (input == null) {
            throw new IllegalStateException(
                "Golden file not found: " + resourceName
            );
        }
        return new String(input.readAllBytes(), StandardCharsets.UTF_8);
    }
}
```

Test dùng:

```java
String expected = readGoldenFile(
    SalesReportCharacterizationTest.class,
    "/golden/sales-report.txt"
);
assertEquals(expected, actual);
```

Đọc resource bằng stream hoạt động cả khi test chạy từ thư mục build hoặc resource nằm trong JAR. Không chuyển URL resource thành `Path` một cách mặc định, vì URL có thể dùng scheme `jar:` thay vì `file:`.

Nếu đầu ra cần được lưu lại để review, hãy ghi actual vào thư mục tạm hoặc artifact CI. Không ghi đè file golden master trong `src/test/resources` trong lúc test chạy; nếu làm vậy, test có thể tự chấp nhận chính đầu ra đang được kiểm tra.

## 6. Golden master không phải là nguồn chân lý tự động

Một hệ thống cũ có thể đã chạy nhiều năm nhưng vẫn có bug. Nếu lấy đầu ra hiện tại làm expected mà không review, test sẽ đóng băng cả bug đó.

Trước khi phê duyệt baseline, hãy kiểm tra:

- Đầu vào có đại diện cho một trường hợp hợp lệ và có ý nghĩa không?
- Kết quả có được đối chiếu với yêu cầu, dữ liệu nghiệp vụ hoặc tính toán độc lập không?
- Có giá trị nào rõ ràng sai như tổng tiền, ngày, đơn vị hoặc trạng thái không?
- Baseline có chứa thông tin nhạy cảm hoặc dữ liệu khách hàng thật không?
- Các trường biến động có phải là một phần của hợp đồng không?
- Người review có hiểu tại sao từng phần của đầu ra là đúng không?

Nếu chưa hiểu một đoạn đầu ra, hãy ghi nhận nó như hành vi hiện tại và đánh dấu phần chưa được xác nhận. Không dùng nó làm bằng chứng rằng nghiệp vụ mong muốn là như vậy.

Một cách an toàn là tạo baseline cho các ví dụ có kết quả đã được kiểm tra thủ công hoặc bằng một nguồn độc lập. Với phép tính quan trọng như thuế hoặc tiền thanh toán, nên có test số học với expected cụ thể bên cạnh snapshot của báo cáo lớn.

## 7. Chuẩn hóa biến động không thuộc hành vi cần kiểm tra

Đầu ra thường chứa dữ liệu thay đổi theo mỗi lần chạy:

- Timestamp hiện tại hoặc ngày tạo file.
- UUID, request ID hoặc số thứ tự tự sinh.
- Đường dẫn tuyệt đối của máy phát triển.
- Tên host, username hoặc thư mục home.
- Thứ tự phần tử lấy từ collection không bảo đảm thứ tự.
- Khoảng trắng, xuống dòng hoặc định dạng locale.
- Metadata do thư viện hoặc phiên bản runtime tạo.

Nếu các giá trị này không thuộc hợp đồng đang kiểm tra, hãy chuẩn hóa trước khi so sánh. Ví dụ, truyền `Clock.fixed(...)` để cố định thời gian hoặc loại bỏ một trường `generatedAt` khỏi biểu diễn so sánh.

Ví dụ chuẩn hóa một trường timestamp trong chuỗi:

```java
static String normalizeGeneratedAt(String output) {
    return output.replaceAll(
        "generatedAt=[^\\r\\n]+",
        "generatedAt=<FIXED>"
    );
}
```

Sau đó:

```java
assertEquals(
    expected,
    normalizeGeneratedAt(actual)
);
```

Regex chỉ là ví dụ cho một định dạng văn bản đơn giản. Với JSON, nên parse thành cây dữ liệu, bỏ hoặc thay trường biến động rồi serialize theo cách ổn định. Không xóa toàn bộ dòng hoặc trường một cách rộng nếu nó có thể chứa dữ liệu nghiệp vụ quan trọng.

Chuẩn hóa phải có lý do và phạm vi rõ. Nếu timestamp là điều người dùng nhìn thấy hoặc là bằng chứng thời điểm giao dịch, không được loại bỏ nó chỉ để test xanh. Khi đó, hãy cố định đồng hồ trong test và kiểm tra timestamp đúng theo hợp đồng.

## 8. Chuẩn hóa JSON trước khi so sánh

So sánh JSON dưới dạng chuỗi có thể tạo diff giả chỉ vì thứ tự key hoặc khoảng trắng. Nếu thứ tự key không có ý nghĩa trong hợp đồng, hãy parse JSON rồi so sánh cấu trúc.

Ví dụ với Jackson:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

final class JsonGoldenAssertions {
    private static final ObjectMapper MAPPER = new ObjectMapper();

    static void assertJsonEquals(String expected, String actual)
            throws IOException {
        JsonNode expectedTree = MAPPER.readTree(expected);
        JsonNode actualTree = MAPPER.readTree(actual);
        assertEquals(expectedTree, actualTree);
    }
}
```

JSON object thường được so sánh theo cấu trúc, không phụ thuộc thứ tự key. Tuy nhiên, thứ tự phần tử trong array có ý nghĩa theo JSON và sẽ được giữ khi so sánh. Nếu array đại diện một tập không có thứ tự, chuẩn hóa bằng cách sắp xếp theo khóa nghiệp vụ đã xác định trước khi so sánh.

Nếu muốn bỏ trường động:

```java
JsonNode tree = MAPPER.readTree(actual);
((ObjectNode) tree).remove("generatedAt");
```

Chỉ làm điều này nếu `generatedAt` không phải hành vi đang được kiểm tra. Tốt hơn nữa là inject `Clock` để tạo thời điểm xác định và giữ assertion về thời gian khi nó thuộc hợp đồng.

## 9. Chuẩn hóa thứ tự collection có chủ đích

Một số đầu ra được tạo từ `HashMap`, truy vấn SQL không có `ORDER BY` hoặc nguồn dữ liệu bất đồng bộ. Thứ tự có thể thay đổi giữa các lần chạy dù tập dữ liệu giống nhau.

Có hai trường hợp:

- **Thứ tự là một phần của hợp đồng:** ví dụ bảng xếp hạng, lịch sử giao dịch hoặc kết quả ưu tiên. Khi đó, giữ nguyên thứ tự và kiểm tra nó.
- **Thứ tự không có ý nghĩa:** ví dụ tập thuộc tính hoặc danh sách tag. Khi đó, chuẩn hóa bằng cách sắp xếp theo một khóa ổn định hoặc so sánh như tập hợp.

Không tự sắp xếp mọi danh sách chỉ để snapshot ổn định. Việc sắp xếp có thể che giấu bug nếu thứ tự thực tế là quan trọng với người dùng.

Ví dụ chuẩn hóa danh sách giao dịch theo ID:

```java
List<TransactionView> normalized = actualTransactions.stream()
    .sorted(Comparator.comparing(TransactionView::id))
    .toList();
```

Khóa sắp xếp phải ổn định và phản ánh mục tiêu test. Nếu nghiệp vụ yêu cầu theo thời gian, dùng timestamp cùng tie-breaker rõ ràng thay vì ID tùy tiện.

## 10. Kiểm soát newline, encoding và locale

Đầu ra văn bản có thể khác giữa Windows và Linux do `CRLF` so với `LF`, hoặc khác encoding và locale. Trước khi tạo baseline, hãy xác định chuẩn của sản phẩm:

- Encoding là UTF-8 hay một encoding khác?
- File dùng `LF` hay `CRLF`?
- Decimal separator là dấu chấm hay dấu phẩy?
- Ngày tháng hiển thị theo locale nào?
- Múi giờ là UTC hay timezone nghiệp vụ?

Nếu hợp đồng yêu cầu định dạng chuẩn, hãy cấu hình production code rõ ràng thay vì phụ thuộc default của máy. Ví dụ, dùng `StandardCharsets.UTF_8`, `Locale.ROOT` hoặc locale nghiệp vụ được truyền vào.

Nếu newline không thuộc hành vi cần kiểm tra, có thể chuẩn hóa `\r\n` và `\r` thành `\n` trước khi so sánh. Nhưng nếu đang tạo file có yêu cầu tương thích với hệ thống Windows cũ, newline có thể là một phần của hợp đồng và cần được kiểm tra chính xác.

Không dùng `Charset.defaultCharset()` hoặc `Locale.getDefault()` một cách ngầm định trong test có mục tiêu chạy đa nền tảng. Cố định chúng ở đầu vào hoặc trong cấu hình của thành phần cần kiểm tra.

## 11. Quản lý diff để người review hiểu được thay đổi

Một snapshot hữu ích cần tạo diff có thể đọc. Nếu lưu một file JSON trên một dòng dài, thay đổi một trường có thể khiến toàn bộ dòng xuất hiện khác. Hãy định dạng output ổn định và có cấu trúc.

Một số cách cải thiện diff:

- Pretty-print JSON với indentation ổn định.
- Giữ một trường trên một dòng nếu dữ liệu là bảng hoặc báo cáo.
- Sắp xếp key chỉ khi thứ tự key không có ý nghĩa.
- Chia snapshot lớn thành các phần theo nghiệp vụ nếu mỗi phần có thể được review độc lập.
- Dùng công cụ hiển thị diff có ngữ cảnh, không chỉ báo “expected != actual”.
- Khi output nhị phân, tạo biểu diễn so sánh có ý nghĩa hoặc dùng công cụ chuyên dụng.

Với PDF, so sánh byte thường dễ thất bại vì metadata, timestamp, object ID hoặc cách nén thay đổi. Nếu mục tiêu là nội dung, có thể trích xuất text và so sánh cấu trúc nội dung. Nếu mục tiêu là bố cục, dùng render trang thành ảnh và review ảnh khác biệt. Nếu mục tiêu là tính toàn vẹn byte, so sánh hash chỉ phù hợp khi file được tạo hoàn toàn xác định.

## 12. Cập nhật golden master là một quyết định cần review

Khi test báo snapshot khác, không nên tự động ghi đè expected. Hãy xem diff và phân loại sai khác:

1. **Thay đổi được yêu cầu:** cập nhật baseline sau khi xác nhận đầu ra mới đúng với yêu cầu.
2. **Bug hồi quy:** sửa implementation để trở lại hành vi đúng, giữ baseline.
3. **Biến động không liên quan:** cải thiện fixture hoặc normalization, rồi xác nhận diff chỉ còn hành vi có ý nghĩa.
4. **Baseline cũ sai:** sửa baseline theo yêu cầu đã xác minh, ghi nhận lý do và bổ sung test cụ thể cho quy tắc.
5. **Chưa rõ:** giữ test đỏ và hỏi người sở hữu nghiệp vụ hoặc reviewer phù hợp.

Một quy trình approval test thường tạo file actual hoặc báo cáo diff để người phát triển xem, sau đó yêu cầu thao tác chấp nhận có chủ đích để cập nhật expected. Tên lệnh phụ thuộc công cụ, nhưng nguyên tắc không đổi: cập nhật snapshot phải là một thay đổi có thể review trong diff của pull request.

Không chạy chế độ “update all snapshots” một cách mù quáng sau một refactor lớn. Nó có thể thay hàng trăm baseline và che giấu hồi quy thật. Hãy cập nhật từng nhóm có phạm vi, xem diff và giải thích thay đổi.

## 13. Dùng golden master để refactor mã nguồn có sẵn

Khi chưa có test cho một module cũ, có thể áp dụng trình tự:

1. Chọn một hàm hoặc luồng có đầu vào có thể kiểm soát và đầu ra có thể quan sát.
2. Tạo fixture đại diện cho trường hợp thường gặp, biên và lỗi quan trọng.
3. Chạy mã hiện tại và lưu output tạm.
4. Review output bằng yêu cầu, dữ liệu độc lập hoặc người hiểu nghiệp vụ.
5. Đưa baseline đã duyệt vào test resources.
6. Chạy test để xác nhận baseline khớp với implementation hiện tại.
7. Refactor từng bước nhỏ, chạy test sau mỗi thay đổi.
8. Khi diff xuất hiện, xác định nó là thay đổi mong muốn, bug hay biến động môi trường.
9. Chỉ cập nhật baseline khi sai khác được giải thích và chấp nhận.
10. Sau khi hiểu quy tắc, bổ sung assertion nhỏ có tên cho các invariant quan trọng.

Golden master tạo một lưới an toàn cho đầu ra tổng thể; test cụ thể diễn đạt quy tắc nghiệp vụ mà nhóm đã hiểu. Kết hợp cả hai giúp chuyển dần từ “biết rằng output đã đổi” sang “biết chính xác quy tắc nào được bảo vệ”.

## 14. Không để snapshot trở thành hợp đồng quá rộng

Snapshot toàn bộ object có thể khóa chặt nhiều chi tiết triển khai:

- Tên trường nội bộ không được công bố.
- Thứ tự thuộc tính không có ý nghĩa.
- Metadata debug hoặc trace.
- Giá trị mặc định do serializer tạo.
- Thông tin môi trường và đường dẫn máy.
- ID nội bộ không thuộc hợp đồng.

Khi một refactor đổi tên trường nội bộ nhưng API công khai không đổi, snapshot toàn object có thể thất bại dù hành vi bên ngoài vẫn đúng. Hãy chọn đúng ranh giới cần bảo vệ: DTO API công khai, báo cáo mà người dùng tải xuống hoặc biểu diễn có ý nghĩa với caller.

Nếu snapshot đang bảo vệ một cấu trúc nội bộ vì chưa thể viết test tốt hơn, hãy ghi rõ đây là characterization tạm thời. Sau khi hiểu module, cân nhắc thay snapshot rộng bằng assertion nhỏ cho các hành vi cần duy trì.

## 15. Kết hợp snapshot với assertion nghiệp vụ

Một golden master không nên là lớp kiểm tra duy nhất cho các quy tắc quan trọng. Ví dụ, snapshot báo cáo có thể thay đổi cùng lúc ở nhiều chỗ và diff khó cho biết tổng tiền sai vì chiết khấu hay vì làm tròn.

Hãy bổ sung test riêng cho invariant:

```java
@Test
void calculatesInvoiceTotalUsingApprovedRoundingRule() {
    Invoice invoice = invoiceWithLines(
        line("BOOK", 2, "100.005"),
        line("PEN", 1, "10.00")
    );

    BigDecimal total = invoiceCalculator.total(invoice);

    assertEquals(
        0,
        new BigDecimal("210.01").compareTo(total)
    );
}
```

Giá trị expected ở đây chỉ minh họa; cần được tính theo chính sách làm tròn thật của miền. Test riêng diễn đạt rõ quy tắc số học. Snapshot báo cáo vẫn có thể bảo vệ cách trình bày và tổ hợp trường dữ liệu.

Với API JSON, hãy có contract test cho trường bắt buộc và kiểu dữ liệu, bên cạnh snapshot payload lớn. Nếu chỉ snapshot toàn JSON, người review có thể bỏ sót một thay đổi phá vỡ tương thích nằm giữa nhiều dòng diff.

## 16. Quản lý snapshot lớn và nhị phân

Đầu ra mẫu có thể rất lớn. Một file nhiều megabyte hoặc hàng nghìn dòng gây khó review, làm repository tăng nhanh và khiến mỗi thay đổi nhỏ tạo diff lớn.

Các lựa chọn:

- Chia đầu ra thành fixture nhỏ theo kịch bản nghiệp vụ.
- Chỉ giữ những phần đại diện đủ để bảo vệ hợp đồng.
- So sánh cấu trúc đã chuẩn hóa thay vì lưu toàn bộ metadata.
- Dùng artifact ngoài repository nếu file quá lớn, nhưng phải bảo đảm CI có thể truy cập một cách xác định và version được.
- Với file nhị phân, lưu hash khi tính xác định; nếu không, kiểm tra các đặc tính nội dung hoặc render.
- Không đưa dữ liệu thật của khách hàng vào fixture; tạo dữ liệu giả có cấu trúc tương tự.

Không cắt snapshot tùy tiện nếu phần bị bỏ có thể chứa lỗi. Hãy xác định các invariant và phần đầu ra cần bảo vệ. Nếu một file lớn có nhiều vùng độc lập, tách thành nhiều test có tên giúp diff dễ review hơn.

## 17. Bảo vệ dữ liệu nhạy cảm trong baseline

Golden master được lưu trong repository và có thể tồn tại lâu trong lịch sử Git. Không lưu trực tiếp:

- Tên, email, số điện thoại hoặc địa chỉ thật của khách hàng.
- Token, API key, cookie hoặc thông tin xác thực.
- Số tài khoản, dữ liệu thanh toán hoặc định danh cá nhân.
- Dữ liệu sản xuất bị ràng buộc bởi hợp đồng hoặc chính sách bảo mật.

Hãy tạo fixture tổng hợp, ẩn danh hóa có kiểm chứng hoặc dùng dữ liệu giả. Chỉ thay chuỗi nhạy cảm bằng placeholder nếu việc đó không làm thay đổi hành vi đang kiểm tra. Với dữ liệu có cấu trúc, chuẩn hóa ở đúng trường thay vì thay mọi chuỗi trông giống email hoặc số điện thoại trên toàn bộ output.

Nếu snapshot đã chứa secret, xóa file khỏi working tree là chưa đủ vì secret có thể còn trong Git history hoặc artifact CI. Cần xử lý theo quy trình bảo mật của tổ chức, bao gồm thu hồi credential khi cần.

## 18. Tránh approval tự động làm mất giá trị review

Một số công cụ có chế độ cập nhật snapshot tự động. Chế độ này thuận tiện khi thay đổi được hiểu, nhưng nguy hiểm nếu được chạy như một bước mặc định trong CI hoặc sau khi test thất bại.

Các thực hành an toàn:

- CI chạy chế độ chỉ xác minh, không tự ghi expected.
- Chỉ developer chủ động chạy lệnh cập nhật sau khi xem actual/diff.
- Pull request chứa cả thay đổi implementation và baseline để reviewer xem cùng nhau.
- Snapshot thay đổi lớn cần giải thích lý do và các kịch bản bị ảnh hưởng.
- Nếu công cụ hỗ trợ approval theo từng file hoặc từng test, ưu tiên phạm vi nhỏ.
- Không chấp nhận tất cả snapshot chỉ để làm pipeline xanh.

Nếu nhóm dùng snapshot testing trong IDE, cần thống nhất cách thao tác update để mọi người hiểu rằng nút “Accept” là phê duyệt hành vi mới, không chỉ là sửa test cho hết đỏ.

## 19. Khi nào nên dùng snapshot, khi nào nên dùng assertion trực tiếp?

| Tình huống | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Một phép tính trả về một số | Assertion trực tiếp | Expected rõ và dễ chẩn đoán. |
| Một DTO nhỏ có vài trường công khai | Assertion theo trường hoặc JSON structural assertion | Diff ngắn và nêu đúng hợp đồng. |
| Báo cáo nhiều trang hoặc văn bản phức tạp | Golden master/approval test | Xem được thay đổi tổng thể. |
| JSON lớn có thứ tự key không quan trọng | So sánh cây JSON đã chuẩn hóa hoặc snapshot cấu trúc | Tránh diff giả do formatting. |
| Hành vi cũ chưa hiểu rõ | Characterization test với baseline được review | Ghi nhận hiện trạng để refactor an toàn. |
| File PDF có metadata thay đổi | So sánh text/layout hoặc kiểm tra đặc tính cụ thể | So sánh byte thường quá nhạy. |
| Giao thức API có schema công bố | Contract/schema test cùng assertion nghiệp vụ | Bảo vệ tương thích rõ hơn snapshot đơn lẻ. |
| Dữ liệu có nhiều giá trị động | Cố định nguồn biến động hoặc test từng phần | Tránh snapshot chập chờn. |

Không có quy tắc “snapshot luôn tốt” hoặc “snapshot luôn xấu”. Chọn kỹ thuật theo kích thước đầu ra, độ ổn định, ý nghĩa hợp đồng và khả năng review.

## 20. Quy trình điều tra khi snapshot thất bại

Khi test báo expected khác actual, hãy xử lý có hệ thống:

1. **Xác nhận test chạy với cùng fixture:** kiểm tra đầu vào, locale, timezone, cấu hình và phiên bản thư viện.
2. **Đọc diff:** xác định vùng thay đổi, không chỉ xem test đỏ.
3. **Phân loại biến động:** dữ liệu thời gian, ID, thứ tự, encoding hay thay đổi nghiệp vụ.
4. **Kiểm tra baseline:** expected có đúng và còn được phê duyệt không?
5. **Tái hiện thay đổi:** chạy test riêng và chạy lại để xem diff có ổn định không.
6. **Đối chiếu yêu cầu:** xác nhận thay đổi có chủ đích hoặc là hồi quy.
7. **Sửa implementation hoặc normalization:** không cập nhật expected chỉ để loại bỏ lỗi.
8. **Cập nhật baseline có review:** nếu thay đổi là đúng, chấp nhận đúng những file liên quan và giải thích lý do.
9. **Bổ sung test cụ thể:** nếu diff làm lộ một quy tắc quan trọng, tạo assertion trực tiếp cho quy tắc đó.

Nếu cùng một test tạo output khác nhau giữa hai lần chạy liên tiếp với cùng fixture, chưa nên cập nhật baseline. Trước hết phải tìm nguồn không xác định; nếu không, golden master sẽ thay đổi tùy máy và mất khả năng phát hiện hồi quy.

## 21. Ví dụ test đầu ra JSON có trường biến động

Giả sử API tạo báo cáo JSON có `reportId` và `generatedAt`. Nếu hai trường này không phải nội dung cần kiểm tra trong test định dạng, có thể chuẩn hóa cây JSON trước khi so sánh:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

static JsonNode normalizeReport(String json, ObjectMapper mapper)
        throws IOException {
    ObjectNode root = (ObjectNode) mapper.readTree(json);
    root.remove("reportId");
    root.remove("generatedAt");
    return root;
}
```

Test:

```java
@Test
void preservesReportContentIgnoringGeneratedMetadata() throws Exception {
    String actual = reportService.generateJson(fixedReportInput());
    String expected = readGoldenFile(
        getClass(), "/golden/report-content.json"
    );

    assertEquals(
        mapper.readTree(expected),
        normalizeReport(actual, mapper)
    );
}
```

Nếu `reportId` hoặc `generatedAt` là một phần của hợp đồng API, không xóa chúng khỏi test. Thay vào đó, inject một nguồn ID và `Clock` xác định để expected có thể kiểm tra chính xác. Normalization không phải công cụ che mọi khác biệt; nó chỉ loại bỏ biến động đã được xác nhận là ngoài phạm vi.

## 22. Giới hạn của golden master với đầu ra có tính toán xác suất hoặc AI

Một số đầu ra không hoàn toàn xác định: mô hình học máy, thuật toán heuristic, hệ thống xếp hạng hoặc nội dung sinh tự động có thể tạo kết quả khác nhau trong một khoảng cho phép. So sánh toàn bộ output byte-by-byte có thể khiến test thất bại dù chất lượng vẫn đạt yêu cầu.

Trong trường hợp này, hãy xác định các đặc tính có thể kiểm tra:

- Cấu trúc bắt buộc và schema.
- Các trường không được để trống.
- Giới hạn độ dài hoặc miền giá trị.
- Các invariant nghiệp vụ.
- Những ví dụ đại diện đã được review.
- Ngưỡng chất lượng hoặc metric có ý nghĩa.
- Hành vi an toàn và các điều kiện từ chối bắt buộc.

Có thể lưu một tập ví dụ golden để theo dõi xu hướng, nhưng không nên coi một câu trả lời duy nhất là expected tuyệt đối nếu hợp đồng cho phép nhiều kết quả hợp lệ. Với đầu ra xác suất, test cần kết hợp kiểm tra cấu trúc, tiêu chí định lượng và đánh giá mẫu có kiểm soát.

## 23. Những lỗi thường gặp khi quản lý đầu ra mẫu

- **Chấp nhận baseline ngay khi sinh:** đóng băng bug hiện tại mà không review.
- **Cập nhật snapshot tự động trong CI:** test đỏ được biến thành xanh mà không có quyết định.
- **Không cố định đầu vào và môi trường:** output thay đổi theo thời gian, locale hoặc thứ tự collection.
- **Chuẩn hóa quá rộng:** xóa mất một khác biệt nghiệp vụ quan trọng.
- **Snapshot quá lớn:** diff khó đọc và reviewer bỏ sót thay đổi.
- **Chỉ dùng snapshot cho mọi quy tắc:** không có assertion rõ cho invariant quan trọng.
- **So sánh byte PDF không phù hợp:** metadata hoặc nén làm test thất bại dù nội dung không đổi.
- **Lưu dữ liệu thật:** baseline làm lộ thông tin nhạy cảm trong repository.
- **Không version baseline:** người review không biết file mẫu đại diện cho hợp đồng nào.
- **Không giải thích diff:** thay đổi output được chấp nhận nhưng không có lý do nghiệp vụ.
- **Dùng thứ tự không ổn định:** test chập chờn hoặc che mất yêu cầu thứ tự thật.
- **Không kiểm tra actual nhiều lần:** snapshot mới được tạo từ một lần chạy không xác định.

## 24. Quy trình TDD dùng golden master cho mã nguồn có sẵn

Một quy trình thực tế có thể gồm:

1. **Chọn luồng có đầu ra quan sát được:** tránh bắt đầu với toàn bộ hệ thống nếu một hàm hoặc use case nhỏ đã đủ.
2. **Tạo fixture xác định:** cố định dữ liệu, thời gian, locale, timezone và các phụ thuộc liên quan.
3. **Chạy mã hiện tại:** tạo đầu ra thực tế và lưu tạm để review.
4. **Xác minh baseline:** đối chiếu với yêu cầu hoặc nguồn độc lập; không coi output cũ mặc nhiên đúng.
5. **Viết characterization test:** so sánh với baseline đã duyệt.
6. **Chạy test xanh:** xác nhận test thực sự đang mô tả implementation hiện tại.
7. **Refactor từng bước:** giữ test chạy sau mỗi thay đổi nhỏ.
8. **Điều tra diff:** phân biệt bug, thay đổi yêu cầu và biến động không liên quan.
9. **Chấp nhận baseline có chủ đích:** chỉ cập nhật phần thay đổi đã được review.
10. **Bổ sung assertion cụ thể:** chuyển các quy tắc đã hiểu thành test nhỏ dễ chẩn đoán.
11. **Chạy hồi quy:** xác nhận cả snapshot và test nghiệp vụ đều xanh.

```mermaid
flowchart TD
    A[Chọn hành vi cũ có đầu ra phức tạp] --> B[Tạo fixture xác định]
    B --> C[Chạy implementation hiện tại]
    C --> D[Review và xác minh baseline]
    D --> E[Characterization test: RED/GREEN]
    E --> F[Refactor từng bước nhỏ]
    F --> G{Đầu ra có thay đổi?}
    G -->|Không| H[Tiếp tục refactor]
    G -->|Có| I[Đọc diff và phân loại]
    I --> J{Thay đổi được xác nhận?}
    J -->|Không| K[Sửa implementation hoặc fixture]
    J -->|Có| L[Review và cập nhật golden master]
    K --> E
    L --> M[Bổ sung assertion cho invariant]
    H --> M
```

## 25. Checklist review golden master và approval test

Trước khi thêm hoặc cập nhật file đầu ra mẫu, hãy kiểm tra:

- [ ] Test có mục tiêu rõ: characterization, bảo vệ hợp đồng hay duyệt thay đổi?
- [ ] Đầu vào, thời gian, locale, timezone và môi trường có xác định không?
- [ ] Baseline đã được đối chiếu với yêu cầu hoặc nguồn đáng tin cậy chưa?
- [ ] Có biết những trường nào là biến động và có lý do chuẩn hóa chúng không?
- [ ] Normalization có giữ lại mọi khác biệt nghiệp vụ quan trọng không?
- [ ] File expected có được đọc ở chế độ chỉ đọc trong test không?
- [ ] CI chỉ xác minh, không tự động ghi đè baseline không?
- [ ] Diff đủ rõ để reviewer hiểu thay đổi không?
- [ ] Snapshot có đang khóa những chi tiết triển khai không thuộc hợp đồng không?
- [ ] Các invariant quan trọng có assertion trực tiếp bổ sung không?
- [ ] Fixture có tránh dữ liệu nhạy cảm và dữ liệu production không?
- [ ] Thay đổi baseline có lý do và được review cùng thay đổi mã không?
- [ ] Test có chạy lặp lại ổn định trên môi trường CI không?

Đầu ra mẫu là công cụ hữu ích để hiểu và bảo vệ hành vi phức tạp của mã nguồn có sẵn. Nó giúp phát hiện sai khác nhanh khi refactor, nhưng chỉ đáng tin khi fixture xác định, baseline được xác minh và diff được review. Không tự động chấp nhận mọi output mới; hãy phân biệt thay đổi mong muốn, bug và biến động không liên quan. Kết hợp golden master với assertion trực tiếp cho invariant quan trọng sẽ tạo một lộ trình an toàn: ghi nhận hành vi cũ, hiểu dần quy tắc, rồi refactor theo các bước nhỏ mà vẫn biết chính xác điều gì đã thay đổi.
