# Quay lại chu trình TDD sau khi khảo sát thay vì giữ nguyên mã thử nghiệm

Khi yêu cầu còn nhiều điểm chưa rõ, nhóm phát triển đôi khi cần viết một đoạn mã ngắn để thử thư viện, kiểm tra định dạng dữ liệu, đo hành vi của một API hoặc so sánh vài phương án kỹ thuật. Hoạt động này thường được gọi là *spike* hoặc khảo sát kỹ thuật. Mục tiêu của spike là giảm điều chưa biết và giúp nhóm đưa ra quyết định. Mục tiêu đó khác với việc xây dựng mã sản phẩm có thể bảo trì lâu dài.

Rủi ro xuất hiện khi đoạn mã khảo sát dần trở thành implementation chính thức. Mã spike thường được viết nhanh, chỉ xử lý dữ liệu mẫu, bỏ qua lỗi, chưa có kiểm thử đầy đủ và có thể chứa giả định chưa được xác nhận. Nếu giữ nguyên rồi bổ sung vài nhánh để kịp giao hàng, nhóm có thể mang theo những quyết định tạm thời mà không biết chúng có đúng với yêu cầu hay không.

Trong Test-Driven Development (TDD), cách chuyển tiếp an toàn là dùng spike để tìm hiểu, ghi lại điều đã học, xác định hợp đồng hành vi rồi quay lại chu trình **Red–Green–Refactor**. Viết kiểm thử từ các ví dụ đã được xác nhận, quan sát chúng thất bại vì hành vi còn thiếu, triển khai tối thiểu để đạt và refactor khi có bằng chứng kiểm thử bảo vệ. Mã khảo sát có thể bị loại bỏ hoàn toàn; kiến thức, dữ liệu thử và quyết định đã xác minh mới là thứ cần được giữ lại.

## Spike giải quyết điều gì?

Spike là một công việc khảo sát có phạm vi nhỏ, thường được giới hạn thời gian, nhằm trả lời một câu hỏi kỹ thuật hoặc làm rõ một vùng chưa chắc chắn. Ví dụ:

- Thư viện CSV hiện tại có đọc được file UTF-8 có BOM và xuống dòng CRLF không?
- API của nhà cung cấp trả status và cấu trúc JSON nào khi dữ liệu không hợp lệ?
- Một truy vấn có thể xử lý khối lượng dữ liệu dự kiến trong giới hạn thời gian không?
- Hai cách lưu trữ có hỗ trợ transaction hoặc khóa theo yêu cầu không?
- Một thư viện có tương thích với phiên bản JDK và framework của dự án không?
- Dữ liệu đầu vào thực tế có những trường hợp biên nào chưa xuất hiện trong tài liệu?

Spike nên trả lời một câu hỏi có thể diễn đạt rõ. “Tìm hiểu toàn bộ hệ thống nhập dữ liệu” quá rộng; “xác nhận parser có giữ được trường rỗng ở cuối dòng CSV hay không” là câu hỏi cụ thể hơn.

Một spike thành công không nhất thiết tạo ra mã sản phẩm. Kết quả có thể là kết luận rằng một thư viện đáp ứng yêu cầu, một giới hạn đã được phát hiện, một lựa chọn bị loại bỏ hoặc một câu hỏi nghiệp vụ cần được xác nhận. Giá trị nằm ở việc nhóm biết thêm điều gì và quyết định tiếp theo dựa trên bằng chứng nào.

## Phân biệt spike, prototype và implementation sản phẩm

Các thuật ngữ này thường bị dùng lẫn nhau, nhưng mục tiêu và tiêu chí hoàn tất khác nhau.

| Loại công việc | Mục tiêu | Tiêu chí hoàn tất | Cách xử lý mã |
|---|---|---|---|
| Spike kỹ thuật | Trả lời câu hỏi chưa rõ, giảm rủi ro. | Có kết luận, bằng chứng và các giả định còn lại. | Thường bỏ đi; chỉ giữ phần đã được xem xét và kiểm chứng nếu có lý do. |
| Prototype | Minh họa một luồng hoặc trải nghiệm để nhận phản hồi. | Người liên quan có thể đánh giá ý tưởng hoặc cách sử dụng. | Có thể bỏ hoặc viết lại sau khi nhận phản hồi. |
| Proof of concept (PoC) | Chứng minh một khả năng kỹ thuật có thể thực hiện. | Có bằng chứng cho một năng lực hoặc tích hợp cụ thể. | Không tự động đủ tiêu chuẩn production. |
| Implementation sản phẩm | Cung cấp hành vi được cam kết và vận hành được. | Đáp ứng yêu cầu, có kiểm thử, xử lý lỗi, bảo mật và khả năng bảo trì phù hợp. | Được duy trì, review và phát triển theo quy trình của dự án. |

Một prototype có thể trông hoàn chỉnh nhưng vẫn chưa xử lý quyền truy cập, dữ liệu sai, tải đồng thời, quan sát vận hành hoặc phục hồi sau lỗi. Một PoC có thể chứng minh rằng thư viện kết nối được tới dịch vụ nhưng chưa chứng minh hệ thống có thể vận hành an toàn khi dịch vụ timeout.

Đừng đánh giá mã dựa vào việc nó “chạy được một lần”. Hãy đánh giá theo mục tiêu mà đoạn mã được tạo ra để phục vụ.

## Thiết kế spike có điểm kết thúc rõ ràng

Trước khi viết mã khảo sát, hãy xác định:

1. **Câu hỏi cần trả lời:** điều gì đang chưa biết và quyết định nào phụ thuộc vào nó?
2. **Phạm vi:** thành phần hoặc luồng nào cần khảo sát, phần nào không thuộc câu hỏi?
3. **Bằng chứng cần thu thập:** dữ liệu mẫu, response, benchmark, log, kết quả thử nghiệm hay tài liệu thư viện?
4. **Giới hạn thời gian:** bao lâu thì dừng để tổng hợp kết quả hoặc yêu cầu thêm quyết định?
5. **Tiêu chí kết thúc:** bằng chứng nào đủ để chọn một phương án hoặc kết luận cần khảo sát tiếp?

Ví dụ, spike kiểm tra parser CSV có thể giới hạn trong nửa ngày và chỉ trả lời ba câu hỏi: thư viện có hỗ trợ BOM không, có giữ trường rỗng cuối dòng không và có xử lý CRLF không. Spike không cần xây dựng màn hình nhập dữ liệu, ghi database hoặc tạo toàn bộ quy trình đơn hàng.

Time-box giúp tránh việc khảo sát kéo dài vô hạn. Khi hết thời gian, hãy tổng hợp điều đã biết và phần còn chưa rõ. Nếu chưa đủ bằng chứng, đề xuất một spike tiếp theo với câu hỏi hẹp hơn hoặc yêu cầu chủ sở hữu nghiệp vụ quyết định.

## Cách cô lập mã khảo sát

Mã spike nên được đặt trong một nhánh, thư mục thử nghiệm hoặc worktree riêng để dễ nhận diện và loại bỏ. Một số nguyên tắc:

- Không đặt mã spike vào package sản phẩm nếu chưa có quyết định đưa nó vào sử dụng.
- Không kết nối môi trường production hoặc dùng credential thật để thử một ý tưởng.
- Không để spike ghi dữ liệu không thể khôi phục vào database, queue hoặc dịch vụ thật.
- Dùng dữ liệu giả hoặc bản sao đã được làm sạch.
- Ghi rõ entry point và cách chạy để người khác có thể tái hiện kết quả.
- Giữ log và sample cần thiết, nhưng không giữ secret, dữ liệu cá nhân hoặc artifact không cần thiết.
- Đánh dấu mã là thử nghiệm nếu nó cần tồn tại tạm thời để người khác xem xét.

Nếu spike cần sửa cấu hình hoặc tạo tài nguyên, ghi lại cách dọn dẹp. Một thử nghiệm dùng cổng mạng, thư mục tạm, container hoặc tài khoản sandbox phải có quy trình giải phóng tài nguyên kể cả khi thử nghiệm thất bại.

## Ghi lại điều đã học, không chỉ lưu đoạn mã

Sau khi khảo sát, hãy tạo một bản ghi ngắn để người khác hiểu vì sao nhóm chọn hướng tiếp theo. Có thể dùng cấu trúc sau:

| Mục | Nội dung cần ghi |
|---|---|
| Câu hỏi | Điều spike được giao trả lời. |
| Phương pháp | Phiên bản thư viện, cấu hình, dữ liệu và lệnh đã thử. |
| Quan sát | Kết quả thực tế, log hoặc ví dụ tái hiện được. |
| Kết luận | Câu hỏi đã được trả lời đến mức nào. |
| Quyết định | Phương án được chọn hoặc bị loại bỏ và lý do. |
| Giả định | Điều đang được giả định nhưng chưa xác minh. |
| Rủi ro còn lại | Trường hợp chưa khảo sát hoặc phụ thuộc chưa được kiểm tra. |
| Bước tiếp theo | Hành vi cần đặc tả, test cần viết hoặc câu hỏi cần hỏi thêm. |

Phân biệt **quan sát**, **giả định** và **quyết định**. Ví dụ: “thư viện trả về chuỗi rỗng cho trường cuối” là quan sát nếu đã tái hiện; “mọi file của đối tác đều có định dạng như vậy” là giả định nếu mới thử một file; “hệ thống phải từ chối trường số lượng rỗng” là quyết định nghiệp vụ nếu chủ sở hữu đã xác nhận.

Không biến một quan sát đơn lẻ thành yêu cầu chung. Nếu mẫu dữ liệu chưa đại diện, hãy ghi rõ giới hạn của bằng chứng.

## Chuyển phát hiện thành hợp đồng hành vi

Trước khi quay lại TDD, hãy chuyển kết quả khảo sát thành mô tả hành vi mà người sử dụng hoặc thành phần gọi có thể quan sát. Một hợp đồng đủ rõ thường trả lời:

- Đầu vào hợp lệ có hình dạng và miền giá trị nào?
- Đầu vào không hợp lệ được xử lý ra sao?
- Kết quả trả về có cấu trúc và ý nghĩa gì?
- Trường hợp biên nào phải được hỗ trợ?
- Có tác dụng phụ nào và chúng xảy ra khi nào?
- Khi một bước thất bại, dữ liệu có bị ghi dở dang không?
- Những giới hạn nào thuộc yêu cầu, những giới hạn nào chỉ là lựa chọn kỹ thuật?

Nếu spike phát hiện một hành vi của thư viện, không mặc định hành vi đó là hợp đồng sản phẩm. Ví dụ, parser có thể âm thầm bỏ qua một trường CSV thừa. Nhóm vẫn cần quyết định ứng dụng nên chấp nhận, cảnh báo hay từ chối dòng dữ liệu đó.

Khi hợp đồng chưa rõ, hãy hỏi người sở hữu quy tắc hoặc ghi nhận câu hỏi cần quyết định. Không dùng kết quả ngẫu nhiên của prototype làm expected cho test.

## Ví dụ xuyên suốt: khảo sát nhập dòng hàng từ CSV

Giả sử ứng dụng cần nhập danh sách dòng hàng từ file CSV do một hệ thống khác xuất ra. Ban đầu, tài liệu chỉ nói file có mã SKU và số lượng. Nhóm chưa biết file thực tế có BOM, loại xuống dòng nào, trường rỗng được biểu diễn ra sao và có cho phép SKU trùng hay không.

### Spike: khám phá định dạng thực tế

Một đoạn mã khảo sát có thể đọc vài mẫu file và in cách tách dòng/trường:

```java
import java.util.Arrays;

final class CsvSpike {
    static void inspect(String sample) {
        for (String line : sample.split("\\R", -1)) {
            System.out.println(Arrays.toString(line.split(",", -1)));
        }
    }
}
```

Mục tiêu của đoạn mã này chỉ là quan sát nhanh dữ liệu. Nó chưa phải parser sản phẩm: chưa xác thực header, chưa xử lý quoting, chưa kiểm tra SKU, chưa phân loại lỗi và chưa bảo đảm không có kết quả một phần.

Sau khi thử các file mẫu, nhóm ghi nhận:

- Một số file bắt đầu bằng UTF-8 BOM.
- File có cả LF và CRLF.
- Có dòng trống ở cuối file.
- Một dòng có trường số lượng rỗng được trả về với phần tử cuối là chuỗi rỗng khi dùng `split(",", -1)`.
- Có SKU xuất hiện hai lần.

Các quan sát này chưa tự quyết định sản phẩm phải làm gì. Sau khi trao đổi với chủ sở hữu nghiệp vụ, nhóm thống nhất hợp đồng cho phiên bản đầu:

1. File dùng UTF-8, có header chính xác `sku,quantity`; BOM ở đầu file được chấp nhận.
2. Chấp nhận LF hoặc CRLF; bỏ qua dòng trống.
3. Hai trường được trim khoảng trắng ở đầu/cuối.
4. SKU phải gồm chữ hoa A–Z, chữ số hoặc dấu gạch nối; không rỗng.
5. Quantity phải là số nguyên dương.
6. SKU trùng trong cùng file là lỗi; không tự cộng dồn.
7. Nếu bất kỳ dòng nào không hợp lệ, toàn bộ lần nhập bị từ chối và không trả danh sách một phần.
8. Định dạng CSV phiên bản này không hỗ trợ trường được quote hoặc dấu phẩy nằm trong giá trị; nếu yêu cầu thay đổi, nhóm sẽ dùng parser CSV đầy đủ.

Điểm quan trọng là hợp đồng được xác nhận sau khi khảo sát. Spike chỉ giúp tìm ra các tình huống cần quyết định.

## Quay lại Red: viết test từ các ví dụ đã xác nhận

Sau khi hợp đồng rõ, tạo các ví dụ có expected độc lập. Ví dụ với Java 17 và JUnit 5:

```java
record OrderLine(String sku, int quantity) {}

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Test;

class OrderCsvImporterTest {
    private final OrderCsvImporter importer = new OrderCsvImporter();

    @Test
    void importsValidRowsAndIgnoresBlankLines() {
        String csv = "sku,quantity\nSKU-1,2\n\nSKU-2,1\n";

        assertEquals(
                List.of(new OrderLine("SKU-1", 2), new OrderLine("SKU-2", 1)),
                importer.importCsv(csv)
        );
    }

    @Test
    void acceptsUtf8BomAndCrLf() {
        String csv = "\uFEFFsku,quantity\r\nSKU-1,2\r\n";

        assertEquals(
                List.of(new OrderLine("SKU-1", 2)),
                importer.importCsv(csv)
        );
    }

    @Test
    void trimsFieldsBeforeCreatingOrderLine() {
        String csv = "sku,quantity\n SKU-1 , 2 \n";

        assertEquals(
                List.of(new OrderLine("SKU-1", 2)),
                importer.importCsv(csv)
        );
    }

    @Test
    void rejectsEmptyQuantity() {
        String csv = "sku,quantity\nSKU-1,\n";

        assertThrows(ImportFormatException.class, () -> importer.importCsv(csv));
    }

    @Test
    void rejectsDuplicateSku() {
        String csv = "sku,quantity\nSKU-1,1\nSKU-1,2\n";

        assertThrows(ImportFormatException.class, () -> importer.importCsv(csv));
    }

    @Test
    void rejectsNonPositiveQuantity() {
        String csv = "sku,quantity\nSKU-1,0\n";

        assertThrows(ImportFormatException.class, () -> importer.importCsv(csv));
    }
}
```

Các ví dụ trên là oracle cho hành vi đã thống nhất. Trước khi có implementation, những test gọi `importCsv` sẽ thất bại vì lớp hoặc hành vi chưa tồn tại. Đó là Red có ý nghĩa nếu test đã được discovery và thất bại vì assertion/thiếu hành vi dự kiến, không phải vì JUnit cấu hình sai.

Không cần đưa mọi quan sát trong spike thành một test sản phẩm. Chỉ giữ những trường hợp thuộc hợp đồng hoặc những lỗi đã được quyết định phải xử lý. Nếu spike phát hiện một định dạng file hiếm nhưng sản phẩm không hỗ trợ định dạng đó, có thể ghi nhận nó là giới hạn thay vì biến thành test mong đợi chấp nhận.

## Green: viết implementation tối thiểu theo hợp đồng

Sau khi test Red đúng lý do, viết mã đủ để đáp ứng hợp đồng. Ví dụ minh họa một parser cho CSV subset đã nêu; nếu sản phẩm cần quoting, escape và dấu phẩy bên trong trường, hãy dùng thư viện CSV thay vì mở rộng parser thủ công.

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

final class ImportFormatException extends RuntimeException {
    ImportFormatException(String message) {
        super(message);
    }
}

final class OrderCsvImporter {
    List<OrderLine> importCsv(String content) {
        if (content == null || content.isEmpty()) {
            throw new ImportFormatException("CSV content is required");
        }

        String normalized = content.startsWith("\uFEFF")
                ? content.substring(1)
                : content;
        String[] lines = normalized.split("\\R", -1);

        if (lines.length == 0 || !"sku,quantity".equals(lines[0].trim())) {
            throw new ImportFormatException("Unexpected CSV header");
        }

        List<OrderLine> result = new ArrayList<>();
        Set<String> seenSkus = new HashSet<>();

        for (int index = 1; index < lines.length; index++) {
            String line = lines[index].trim();
            if (line.isEmpty()) {
                continue;
            }

            String[] fields = line.split(",", -1);
            if (fields.length != 2) {
                throw new ImportFormatException("Invalid field count at row " + (index + 1));
            }

            String sku = fields[0].trim();
            String quantityText = fields[1].trim();
            if (!sku.matches("[A-Z0-9-]+")) {
                throw new ImportFormatException("Invalid SKU at row " + (index + 1));
            }

            int quantity;
            try {
                quantity = Integer.parseInt(quantityText);
            } catch (NumberFormatException error) {
                throw new ImportFormatException("Invalid quantity at row " + (index + 1));
            }
            if (quantity <= 0) {
                throw new ImportFormatException("Quantity must be positive at row " + (index + 1));
            }
            if (!seenSkus.add(sku)) {
                throw new ImportFormatException("Duplicate SKU at row " + (index + 1));
            }

            result.add(new OrderLine(sku, quantity));
        }

        return List.copyOf(result);
    }
}
```

Danh sách kết quả chỉ được trả về sau khi toàn bộ file đã được kiểm tra. Nếu một dòng lỗi, phương thức ném ngoại lệ và người gọi không nhận được danh sách một phần. Đây là hành vi all-or-nothing trong phạm vi ví dụ. Nếu nghiệp vụ cần nhập từng dòng hợp lệ và báo lỗi riêng cho dòng sai, hợp đồng và kiểu kết quả phải được thiết kế khác.

Chạy lại các test. Nếu chúng đạt, Green đã hoàn thành cho các ví dụ đang có. Tiếp tục bổ sung các trường hợp đã được xác nhận như header sai, SKU rỗng, quantity không phải số nguyên, dòng thừa trường và file chỉ có header.

## Refactor sau khi hành vi đã được bảo vệ

Khi test đạt, cải thiện cấu trúc từng bước nhỏ. Với parser ví dụ, có thể:

- Tách `parseLine` để xử lý một dòng.
- Tách `parseQuantity` để chuyển đổi và kiểm tra miền giá trị.
- Dùng một kiểu kết quả lỗi có mã và số dòng thay vì thông điệp chuỗi.
- Chuyển quy tắc SKU thành validator riêng nếu nhiều use case dùng chung.
- Thay parser thủ công bằng thư viện CSV nếu hợp đồng mở rộng hỗ trợ quoted field.
- Tách việc đọc file khỏi việc parse nội dung để unit test không cần filesystem.

Sau mỗi thay đổi cấu trúc, chạy lại các test hiện có và giữ nguyên expected. Nếu muốn thay đổi hành vi, chẳng hạn quyết định SKU trùng sẽ được cộng dồn thay vì từ chối, hãy viết hoặc sửa test theo quyết định nghiệp vụ riêng trước khi sửa implementation. Không gọi thay đổi hành vi là refactor.

## Mã spike nên được giữ, viết lại hay loại bỏ?

Không có quy tắc rằng mọi dòng mã khảo sát đều phải xóa ngay, nhưng không nên mặc định chúng đủ tiêu chuẩn sản phẩm. Hãy quyết định theo bằng chứng:

| Tình huống | Cách xử lý |
|---|---|
| Mã chỉ in dữ liệu hoặc thử API một lần. | Bỏ sau khi lưu kết quả và kết luận cần thiết. |
| Mã chứa giả định chưa được xác nhận. | Không đưa vào sản phẩm; chuyển giả định thành câu hỏi hoặc test sau khi được quyết định. |
| Một thuật toán đã được chứng minh phù hợp và có thể tái sử dụng. | Xem xét chuyển phần nhỏ cần thiết, viết test đặc tả độc lập, review và refactor trước khi dùng. |
| Một thư viện hoặc adapter được chọn sau spike. | Tạo adapter sản phẩm theo hợp đồng, có kiểm thử request/response và lỗi; không bê nguyên harness thử nghiệm. |
| Spike tạo ra fixture có giá trị. | Làm sạch dữ liệu, loại thông tin nhạy cảm và chuyển thành test fixture có expected rõ ràng. |
| Kết quả khảo sát không còn phù hợp sau khi yêu cầu thay đổi. | Loại bỏ hoặc đánh dấu lỗi thời; không giữ như tài liệu chuẩn. |

Nếu quyết định tái sử dụng một đoạn mã, hãy xem nó như mã mới được đưa vào sản phẩm: đọc lại từng nhánh, xác định hợp đồng, viết test, kiểm tra lỗi và bảo mật, review dependency và loại bỏ phần chỉ phục vụ khảo sát. “Đã chạy được trong spike” không thay thế các bước đó.

## Không chuyển nguyên test spike thành test sản phẩm một cách máy móc

Test trong spike có thể chỉ kiểm tra rằng một thư viện trả về một giá trị trên một mẫu. Điều đó hữu ích để trả lời câu hỏi kỹ thuật nhưng chưa chắc phản ánh hành vi sản phẩm.

Ví dụ, spike có thể kiểm tra:

```java
assertEquals(2, parser.parse(sample).size());
```

Test này không nói rõ hai dòng nào phải có, trường nào bắt buộc hoặc dòng sai được xử lý thế nào. Khi chuyển sang TDD, hãy viết test từ hợp đồng nghiệp vụ:

```java
assertEquals(
        List.of(new OrderLine("SKU-1", 2), new OrderLine("SKU-2", 1)),
        importer.importCsv(csv)
);
```

Expected cần được xác nhận độc lập. Nếu chỉ sao chép output của spike thành expected, test có thể hợp thức hóa lỗi của chính đoạn mã khảo sát.

## Xử lý khi spike phát hiện yêu cầu chưa rõ

Đôi khi khảo sát kỹ thuật làm lộ một câu hỏi nghiệp vụ mà trước đó chưa ai nhận ra. Ví dụ:

- Nếu file có SKU trùng, cộng dồn hay báo lỗi?
- Nếu một dòng sai, từ chối cả file hay nhập các dòng còn lại?
- Nếu đối tác trả 202, chờ kết quả hay trả trạng thái đang xử lý?
- Nếu một thao tác timeout sau khi server đã nhận yêu cầu, có được gửi lại không?
- Nếu hai cập nhật đến đồng thời, phiên bản nào được xem là hợp lệ?

Đây không phải vấn đề có thể giải quyết chỉ bằng lựa chọn thư viện. Hãy đưa ra ví dụ đầu vào và các kết quả có thể xảy ra, yêu cầu chủ sở hữu nghiệp vụ xác nhận rồi mới tạo test. Nếu chưa có quyết định, giữ câu hỏi trong danh sách chưa giải quyết và tránh đóng băng một giả định thành implementation.

## Khi spike đã đi quá xa và trở thành mã sản phẩm

Đôi khi nhóm phát hiện mã khảo sát đã được merge hoặc đang phục vụ người dùng. Không nên giả vờ rằng có thể xóa bỏ tác động lịch sử. Hãy chuyển nó về quy trình kiểm soát:

1. Xác định ranh giới công khai và hành vi mà người dùng hiện tại đang dựa vào.
2. Thu thập ví dụ thực tế đã được làm sạch và xác nhận với chủ sở hữu sản phẩm.
3. Viết characterization test để ghi nhận hành vi hiện tại tại các ranh giới cần bảo vệ.
4. Phân biệt hành vi cần giữ với lỗi cần sửa và giả định chưa được xác nhận.
5. Bổ sung test cho hành vi đúng theo yêu cầu trước khi sửa lỗi.
6. Refactor từng phần nhỏ, chạy test sau mỗi bước.
7. Nếu cần thay đổi hợp đồng, có kế hoạch tương thích và thông báo phù hợp cho bên sử dụng.

Characterization test ghi lại điều hệ thống đang làm; nó không tự chứng minh điều đó là đúng. Nếu hành vi hiện tại trái với yêu cầu, cần một test mới mô tả kết quả đúng và xử lý như thay đổi hành vi.

## Quy trình hoàn chỉnh từ khảo sát đến TDD

1. **Nhận diện điều chưa biết.** Viết một câu hỏi cụ thể ảnh hưởng đến quyết định kỹ thuật hoặc nghiệp vụ.
2. **Time-box spike.** Giới hạn phạm vi, thời gian, dữ liệu và môi trường thử nghiệm.
3. **Thu thập bằng chứng.** Lưu input, output, phiên bản công cụ, cấu hình và kết quả có thể tái hiện.
4. **Tổng hợp kết luận.** Tách quan sát, giả định, quyết định và rủi ro còn lại.
5. **Chốt hợp đồng hành vi.** Xác nhận đầu vào, kết quả, lỗi, tác dụng phụ và trường hợp biên với đúng chủ sở hữu.
6. **Loại bỏ hoặc cách ly mã spike.** Giữ lại ghi chú và fixture đã làm sạch; không đưa mã thử nghiệm vào sản phẩm theo mặc định.
7. **Viết test theo ví dụ.** Chọn các tình huống bình thường, biên, sai và chồng lấn theo hợp đồng.
8. **Xác nhận Red.** Chạy test và kiểm tra nó thất bại vì hành vi chưa có hoặc sai.
9. **Triển khai tối thiểu để Green.** Viết mã theo hợp đồng, không mang thêm giả định ngoài phạm vi.
10. **Refactor.** Cải thiện cấu trúc khi test bảo vệ hành vi.
11. **Mở rộng bằng chứng.** Bổ sung property, integration, contract hoặc performance test nếu rủi ro yêu cầu.
12. **Đóng spike.** Ghi lại kết luận cuối, liên kết test và quyết định, dọn tài nguyên và đóng nhánh/thư mục thử nghiệm.

```mermaid
flowchart TD
    A[Phát hiện điều chưa biết] --> B[Time-box spike]
    B --> C[Thử nghiệm và thu thập bằng chứng]
    C --> D[Tổng hợp quan sát, giả định và rủi ro]
    D --> E{Hợp đồng hành vi đã rõ?}
    E -->|Chưa| F[Làm rõ với chủ sở hữu hoặc khảo sát hẹp hơn]
    F --> D
    E -->|Rồi| G[Loại bỏ hoặc cách ly mã spike]
    G --> H[Viết test theo ví dụ]
    H --> I[Red: xác nhận thất bại đúng lý do]
    I --> J[Green: triển khai tối thiểu]
    J --> K[Refactor và chạy lại test]
    K --> L[Bổ sung kiểm thử ranh giới cần thiết]
    L --> M[Đóng spike và lưu quyết định]
```

## Những sai lầm thường gặp

- **Giữ nguyên mã spike vì nó đã chạy:** mã có thể thiếu validation, xử lý lỗi, bảo mật và test. Chỉ tái sử dụng sau khi review như mã sản phẩm.
- **Spike không có câu hỏi cụ thể:** khảo sát lan rộng và khó biết khi nào dừng. Xác định một câu hỏi và tiêu chí kết thúc.
- **Không giới hạn thời gian:** spike trở thành implementation kéo dài nhưng không có hợp đồng. Time-box và tổng hợp kết quả đúng hạn.
- **Coi hành vi thư viện là yêu cầu sản phẩm:** thư viện có thể chấp nhận dữ liệu mà nghiệp vụ muốn từ chối. Chốt hợp đồng độc lập.
- **Dùng output spike làm expected:** lỗi trong prototype bị biến thành chuẩn. Expected phải được xác nhận từ yêu cầu hoặc nguồn độc lập.
- **Bỏ qua giả định:** một mẫu dữ liệu được xem như đại diện cho mọi trường hợp. Ghi rõ miền đã thử và giới hạn bằng chứng.
- **Giữ lại test chỉ kiểm tra “không ném lỗi”:** test không xác nhận kết quả nghiệp vụ. Viết assertion cụ thể theo hợp đồng.
- **Bổ sung tính năng trực tiếp vào prototype:** cấu trúc tạm thời ngày càng phức tạp và khó kiểm soát. Quay lại Red–Green–Refactor với test bảo vệ.
- **Gộp làm rõ yêu cầu với refactor:** thay đổi cấu trúc và thay đổi hành vi cùng lúc làm khó điều tra. Tách quyết định và bước triển khai.
- **Không dọn tài nguyên spike:** container, tài khoản, queue hoặc dữ liệu thử còn tồn tại và ảnh hưởng môi trường khác. Có checklist cleanup.
- **Không ghi kết luận:** người khác phải khảo sát lại hoặc hiểu nhầm vì sao chọn phương án. Lưu kết quả và liên kết tới test/hợp đồng.

## Checklist chuyển từ spike sang TDD

- [ ] Spike có câu hỏi, phạm vi và giới hạn thời gian rõ ràng.
- [ ] Bằng chứng có thể tái hiện, gồm dữ liệu mẫu, phiên bản công cụ và cấu hình liên quan.
- [ ] Quan sát, giả định, quyết định và rủi ro được ghi tách biệt.
- [ ] Hành vi sản phẩm đã được xác nhận với chủ sở hữu phù hợp.
- [ ] Đầu vào hợp lệ, đầu vào sai, trường hợp biên và tác dụng phụ đã được xác định.
- [ ] Expected của test đến từ hợp đồng độc lập, không sao chép mù quáng output spike.
- [ ] Mã khảo sát đã được bỏ, cách ly hoặc review lại trước khi tái sử dụng.
- [ ] Test mới thất bại vì hành vi chưa có hoặc sai, không phải do setup/discovery.
- [ ] Implementation được viết tối thiểu để đạt Green.
- [ ] Refactor giữ nguyên expected và ý nghĩa hành vi.
- [ ] Có kiểm thử tích hợp hoặc kiểm thử khác cho ranh giới mà unit test không bao phủ.
- [ ] Tài nguyên, credential thử nghiệm và dữ liệu tạm đã được dọn dẹp.
- [ ] Kết luận spike và quyết định kỹ thuật được lưu để người sau không phải khảo sát lại.

Khảo sát kỹ thuật giúp nhóm học nhanh khi yêu cầu hoặc công nghệ còn chưa rõ, nhưng mã khảo sát không tự trở thành mã sản phẩm. Hãy giữ lại bằng chứng và kiến thức, chuyển kết luận thành hợp đồng hành vi, rồi bắt đầu lại bằng các kiểm thử Red có expected rõ ràng. Khi implementation đạt Green và được refactor dưới sự bảo vệ của test, nhóm có thể biến điều đã học từ spike thành phần mềm có thể hiểu, kiểm tra và duy trì lâu dài.
