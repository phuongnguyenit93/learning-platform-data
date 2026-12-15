# Quản lý tệp mẫu và dữ liệu nhạy cảm khi cần kiểm thử thực tế

Trong Test-Driven Development (TDD), kiểm thử cần dữ liệu đủ thực tế để mô tả hành vi, nhưng dữ liệu và tệp mẫu cũng phải an toàn, ổn định và dễ quản lý. Một kiểm thử đọc hóa đơn, ảnh tải lên, tệp CSV hoặc phản hồi API cần có fixture phù hợp. Nếu fixture chứa thông tin cá nhân, thông tin xác thực hoặc dữ liệu nội bộ thật, việc lưu và chia sẻ chúng có thể tạo rủi ro bảo mật và quyền riêng tư.

Mục tiêu là tạo môi trường kiểm thử có thể tái lập mà không đưa dữ liệu thật hoặc bí mật không cần thiết vào mã nguồn. Ưu tiên dữ liệu tổng hợp (synthetic data), tệp mẫu nhỏ và đã được kiểm tra, tài nguyên tạm do test sở hữu, cùng cơ chế cấp thông tin xác thực riêng cho môi trường kiểm thử tích hợp. Với JUnit 5, `src/test/resources`, `@TempDir` và `try-with-resources` là những công cụ hữu ích để tổ chức và quản lý vòng đời tệp.

## 1. Phân loại dữ liệu và xác định mục đích kiểm thử

Trước khi tạo fixture, hãy xác định dữ liệu thuộc loại nào và test cần chứng minh điều gì.

| Loại dữ liệu | Ví dụ | Cách dùng phù hợp |
|---|---|---|
| Dữ liệu tổng hợp | Tên giả, mã đơn hàng giả, số tiền do test tạo | Lựa chọn ưu tiên cho unit test và phần lớn integration test |
| Tệp mẫu công khai hoặc do nhóm tạo | CSV mẫu, ảnh minh họa, JSON nhỏ | Có thể lưu trong repository sau khi kiểm tra nội dung và metadata |
| Dữ liệu đã khử nhận dạng | Bản ghi được xử lý để không còn nhận diện cá nhân | Chỉ dùng khi có quy trình được phê duyệt và rủi ro tái nhận diện đã được đánh giá |
| Dữ liệu giả danh (pseudonymized) | ID thật được thay bằng mã khác nhưng còn bảng ánh xạ | Vẫn là dữ liệu nhạy cảm; cần kiểm soát truy cập và lưu trữ riêng |
| Dữ liệu sản xuất nguyên gốc | Bản sao đơn hàng, khách hàng hoặc giao dịch thật | Không đưa trực tiếp vào fixture hoặc repository; chỉ xem xét qua quy trình được phê duyệt riêng |
| Bí mật và thông tin xác thực | API key, mật khẩu, token, private key | Không lưu trong fixture, mã nguồn, log hoặc lịch sử Git |

Hãy hỏi: test có thực sự cần dữ liệu thật không? Thông thường, câu trả lời là không. Nếu chỉ cần kiểm tra cách parser xử lý một địa chỉ, tạo một địa chỉ giả có cấu trúc phù hợp. Nếu cần kiểm tra API từ chối token hết hạn, dùng token giả hoặc máy chủ mô phỏng thay vì token thật.

## 2. Ưu tiên dữ liệu tổng hợp

Dữ liệu tổng hợp được tạo cho mục đích kiểm thử, không sao chép trực tiếp hồ sơ của người thật. Nó giúp kiểm soát đầu vào, tạo được trường hợp biên và chia sẻ an toàn hơn giữa các lập trình viên.

Ví dụ một fixture JSON có thể dùng trong test:

```json
{
  "customerId": "CUST-TEST-001",
  "email": "buyer@example.test",
  "orderId": "ORDER-TEST-100",
  "total": 125000,
  "currency": "VND"
}
```

Tên miền `.test` dành cho kiểm thử và tránh vô tình gửi thư đến địa chỉ thật. Mã định danh nên thể hiện rõ đây là dữ liệu thử nghiệm, ví dụ `ORDER-TEST-100` hoặc `SKU-TEST-01`.

### Tạo dữ liệu có chủ đích

Một bộ dữ liệu hữu ích nên bao gồm:

- Trường hợp hợp lệ phổ biến để kiểm tra luồng thành công.
- Giá trị biên như chuỗi rỗng, số 0, giá trị lớn nhất được phép và kích thước tệp sát giới hạn.
- Trường bị thiếu, giá trị `null`, sai định dạng hoặc phần tử trùng khi hợp đồng có quy định.
- Nội dung Unicode, ký tự đặc biệt và khoảng trắng nếu parser hoặc giao diện phải hỗ trợ.
- Tệp bị cắt cụt, sai phần mở rộng, sai MIME type hoặc cấu trúc hỏng nếu cần kiểm tra xử lý lỗi.

Không cần tạo một bộ fixture lớn cho mọi test. Chọn tập dữ liệu nhỏ nhất đại diện cho các quy tắc quan trọng. Nếu cần nhiều biến thể, tạo dữ liệu bằng factory hoặc builder có seed cố định để kết quả có thể tái lập.

### Tránh dữ liệu tổng hợp giống thông tin thật một cách nguy hiểm

Không dùng số điện thoại, email, địa chỉ hoặc số định danh có thể thuộc về người thật chỉ vì chúng trông giống dữ liệu mẫu. Dùng miền dành riêng cho kiểm thử, dải số được tổ chức quy định hoặc giá trị giả rõ ràng. Với dữ liệu thanh toán, không dùng thông tin thẻ thật; nếu nhà cung cấp có bộ số thẻ thử nghiệm công khai, chỉ dùng theo hướng dẫn của môi trường sandbox.

## 3. Khử nhận dạng không đồng nghĩa với đổi tên

Đôi khi nhóm cần dữ liệu có phân bố hoặc cấu trúc gần với dữ liệu thực tế để kiểm tra hiệu năng, migration hoặc tương thích. Trước khi sử dụng, cần hiểu các mức xử lý:

- **Ẩn danh hóa (anonymization):** xử lý để cá nhân không còn có thể được nhận diện một cách hợp lý, kể cả khi kết hợp với dữ liệu khác có thể truy cập.
- **Giả danh hóa (pseudonymization):** thay định danh trực tiếp bằng mã khác, nhưng vẫn có thể liên kết lại bằng bảng ánh xạ hoặc thông tin bổ sung.
- **Che dữ liệu (masking):** ẩn một phần giá trị hiển thị, ví dụ chỉ giữ vài ký tự cuối. Phần còn lại hoặc các thuộc tính khác vẫn có thể nhận diện cá nhân.

Thay tên khách hàng bằng `Customer A` chưa chắc đã khử nhận dạng. Một bản ghi vẫn có thể nhận diện qua địa chỉ, thời gian giao dịch, sản phẩm hiếm, nội dung ghi chú tự do hoặc tổ hợp thuộc tính. Dữ liệu giả danh vẫn cần được bảo vệ như dữ liệu nhạy cảm nếu còn khả năng liên kết lại.

Nếu dự án thật sự cần bản sao dữ liệu thực tế, hãy tuân thủ quy trình quản trị dữ liệu của tổ chức: có phê duyệt, xác định mục đích, giảm thiểu trường được sao chép, xử lý định danh và dữ liệu tự do, kiểm tra khả năng tái nhận diện, giới hạn người truy cập, mã hóa, ghi nhận truy cập và đặt thời hạn xóa. Không tự trích xuất database sản xuất để tạo fixture cá nhân.

## 4. Tổ chức tệp mẫu trong dự án

Các tệp mẫu nhỏ, ổn định và không chứa dữ liệu nhạy cảm có thể đặt trong `src/test/resources`. Cấu trúc thư mục nên phản ánh loại fixture hoặc thành phần sử dụng:

```text
src/
  test/
    java/
      com/example/imports/
        CsvImportServiceTest.java
    resources/
      fixtures/
        csv/
          orders-valid.csv
          orders-empty.csv
          orders-invalid-header.csv
        json/
          order-valid.json
          order-missing-customer.json
        documents/
          invoice-sample.pdf
```

Tên tệp nên nói rõ tình huống, chẳng hạn `orders-invalid-header.csv`, thay vì `test2.csv`. Giữ fixture nhỏ và tập trung; tệp vài trăm kilobyte thường đủ cho kiểm thử parser. Nếu cần tệp rất lớn để đo hiệu năng, hãy tạo trong bước benchmark hoặc lấy từ kho lưu trữ kiểm thử được kiểm soát, không làm phình repository của unit test.

### Ghi lại nguồn và ý nghĩa fixture

Với fixture không hiển nhiên, có thể thêm README ngắn trong thư mục fixture hoặc chú thích trong test để ghi:

- Test nào sử dụng tệp.
- Trường hợp mà tệp đại diện.
- Cách tạo hoặc cập nhật tệp.
- Định dạng, encoding và quy ước dòng.
- Xác nhận tệp chỉ chứa dữ liệu tổng hợp hoặc nguồn công khai được phép dùng.

Không ghi thông tin bí mật vào README hoặc metadata. Không cần tài liệu riêng cho từng tệp chỉ có một dòng; hãy chọn mức ghi chú giúp người bảo trì hiểu và tái tạo fixture.

## 5. Đọc tệp mẫu từ classpath với JUnit 5

Tệp trong `src/test/resources` được đưa vào classpath kiểm thử. Có thể đọc bằng `getResourceAsStream`, tránh phụ thuộc vào thư mục làm việc hiện tại của máy chạy test.

Ví dụ, test đọc CSV mẫu:

```java
import org.junit.jupiter.api.Test;

import java.io.InputStream;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

class CsvImportServiceTest {
    @Test
    void importsRowsFromSampleFile() throws Exception {
        // Arrange
        try (InputStream input = getClass().getResourceAsStream(
                "/fixtures/csv/orders-valid.csv")) {
            assertNotNull(input, "Sample fixture must exist on the test classpath");

            String csv = new String(input.readAllBytes(), StandardCharsets.UTF_8);

            // Act
            var result = new CsvImportService().parse(csv);

            // Assert
            assertEquals(2, result.size());
        }
    }
}
```

`getResourceAsStream` trả về `null` nếu không tìm thấy tệp, vì vậy test kiểm tra fixture tồn tại trước khi đọc. `try-with-resources` bảo đảm stream được đóng cả khi assertion hoặc parser phát sinh lỗi. Ví dụ giả định parser nhận chuỗi CSV và fixture có hai dòng dữ liệu; hãy điều chỉnh theo định dạng thực tế của dự án.

Không ghi đè trực tiếp lên tệp trong classpath. Fixture đóng gói cùng test nên được xem là dữ liệu chỉ đọc. Nếu test cần chỉnh sửa hoặc tạo tệp, hãy sao chép sang thư mục tạm riêng.

## 6. Dùng `@TempDir` cho tệp được tạo trong quá trình kiểm thử

JUnit 5 hỗ trợ `@TempDir` để cấp thư mục tạm cho test và tự quản lý việc dọn dẹp theo phạm vi. Đây là lựa chọn phù hợp cho test xuất báo cáo, ghi file, giải nén hoặc thay đổi nội dung tệp.

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ReportWriterTest {
    @TempDir
    Path tempDir;

    @Test
    void writesReportToTemporaryDirectory() throws Exception {
        // Arrange
        Path output = tempDir.resolve("report.txt");
        ReportWriter writer = new ReportWriter();

        // Act
        writer.write(output, "Synthetic test report");

        // Assert
        assertEquals("Synthetic test report", Files.readString(output));
    }
}
```

Thư mục tạm giúp test không ghi vào thư mục dự án hoặc một đường dẫn cố định dùng chung. Mỗi test có vùng làm việc riêng, nhờ đó giảm xung đột khi chạy song song. Không cần tự xóa từng tệp do `@TempDir` sở hữu; chỉ tự đóng những tài nguyên mở như stream hoặc channel.

### Sao chép fixture sang thư mục tạm trước khi thay đổi

```java
@Test
void processesACopyOfSampleFile(@TempDir Path tempDir) throws Exception {
    Path workingCopy = tempDir.resolve("orders.csv");

    try (InputStream input = getClass().getResourceAsStream(
            "/fixtures/csv/orders-valid.csv")) {
        assertNotNull(input);
        Files.copy(input, workingCopy);
    }

    importService.normalizeFile(workingCopy);

    assertTrue(Files.size(workingCopy) > 0);
}
```

Đoạn ví dụ cần các import `InputStream`, `Files`, `Path`, `Test`, `TempDir`, `assertNotNull` và `assertTrue`. `importService` là đối tượng được khởi tạo theo fixture của dự án. Tệp gốc trong classpath không bị thay đổi; test chỉ sửa bản sao trong thư mục tạm.

## 7. Quản lý bí mật và thông tin xác thực

Bí mật gồm API key, access token, mật khẩu, private key, chuỗi kết nối có thông tin đăng nhập, cookie phiên và các giá trị cho phép truy cập tài nguyên. Những giá trị này không phải test data thông thường.

### Không đặt bí mật trong mã nguồn hoặc fixture

Không viết trực tiếp bí mật vào:

- Mã Java, tệp `.properties`, YAML hoặc JSON được commit.
- Tệp `.env` thật, script chạy test hoặc cấu hình IDE chia sẻ.
- Tệp fixture, snapshot, ảnh chụp màn hình hoặc bản ghi HTTP.
- Assertion message, exception message, log hoặc báo cáo kiểm thử.
- Tham số dòng lệnh có thể xuất hiện trong lịch sử shell hoặc danh sách tiến trình.

Một chuỗi trông giống token dù đã hết hạn vẫn có thể bị hiểu là thông tin xác thực và bị lạm dụng nếu còn hiệu lực ở hệ thống khác. Dùng giá trị giả rõ ràng như `TEST_TOKEN_PLACEHOLDER` trong unit test.

### Tiêm cấu hình từ môi trường kiểm thử

Nếu integration test thật sự cần thông tin xác thực, lấy chúng từ secret manager hoặc cơ chế quản lý bí mật của CI và chỉ cấp cho job cần thiết. Mã test nên nhận cấu hình qua đối tượng cấu hình hoặc dependency injection thay vì rải lời gọi đọc biến môi trường trong logic nghiệp vụ.

Ví dụ về cách kiểm tra cấu hình bắt buộc mà không ghi giá trị bí mật ra log:

```java
String token = System.getenv("TEST_SERVICE_TOKEN");
if (token == null || token.isBlank()) {
    throw new IllegalStateException("TEST_SERVICE_TOKEN is required");
}

TestServiceClient client = new TestServiceClient(token);
```

Đoạn này chỉ minh họa điểm lấy cấu hình trong một test harness; không đưa token vào exception, assertion message hoặc log. Với dự án lớn, hãy đọc biến môi trường ở lớp cấu hình và truyền client đã cấu hình vào test.

### Ưu tiên sandbox và thông tin xác thực có phạm vi hẹp

Khi cần kiểm tra tích hợp với dịch vụ bên ngoài:

- Dùng sandbox hoặc endpoint thử nghiệm do nhà cung cấp cung cấp.
- Tạo tài khoản và token riêng cho kiểm thử, không dùng tài khoản cá nhân hoặc production.
- Chỉ cấp quyền tối thiểu cần thiết và giới hạn tài nguyên mà token truy cập được.
- Đặt thời hạn ngắn, hỗ trợ thu hồi và xoay vòng thông tin xác thực.
- Không dùng bí mật trong unit test; thay phụ thuộc bằng stub, fake hoặc mock khi mục tiêu là kiểm tra logic.
- Tách job tích hợp cần bí mật khỏi job kiểm thử đơn vị chạy trên mọi pull request nếu quyền truy cập không cần thiết.

Nếu test không cần gọi hệ thống thật, hãy mô phỏng phản hồi bằng test double hoặc máy chủ giả lập. Điều đó giảm chi phí, tránh tạo giao dịch thật và làm kết quả ổn định hơn.

## 8. Không để dữ liệu nhạy cảm lọt vào log và báo cáo

Một test có thể không lưu dữ liệu vào repository nhưng vẫn làm lộ thông tin qua log. Ví dụ, parser ném ngoại lệ chứa toàn bộ dòng CSV hoặc HTTP client ghi request header `Authorization` khi bật debug.

Hãy áp dụng các nguyên tắc:

- Chỉ log mã fixture hoặc ID giả, không log toàn bộ bản ghi nhạy cảm.
- Che hoặc loại bỏ header xác thực, cookie, token và chuỗi kết nối khỏi log.
- Tránh đưa dữ liệu đầu vào đầy đủ vào assertion message nếu dữ liệu có thể nhạy cảm.
- Khi test thất bại, báo tên trường và loại lỗi thay vì in toàn bộ payload.
- Kiểm tra báo cáo JUnit, snapshot, artifact CI và tệp đính kèm trước khi chia sẻ.
- Dùng dữ liệu tổng hợp trong ảnh chụp màn hình, video ghi lại và tài liệu hướng dẫn.

Việc che một phần chuỗi không luôn đủ. Nếu một trường hoặc tổ hợp thuộc tính vẫn có thể nhận diện cá nhân, hãy loại bỏ hoặc thay bằng dữ liệu tổng hợp.

## 9. Bảo vệ tệp mẫu và artifact kiểm thử

Tệp mẫu có thể chứa metadata ngoài phần nội dung hiển thị. PDF có thể có tên tác giả; ảnh có thể chứa EXIF như vị trí GPS; tài liệu văn phòng có thể lưu tên người tạo, comment hoặc lịch sử sửa đổi; tệp HAR có thể chứa cookie và header xác thực.

Trước khi thêm fixture vào Git:

1. Kiểm tra nội dung, metadata và các phần nhúng.
2. Xóa thông tin định danh, comment, lịch sử và thuộc tính không cần thiết.
3. Kiểm tra tệp nén hoặc archive có chứa dữ liệu ngoài dự kiến không.
4. Xác nhận fixture được tạo tổng hợp hoặc có nguồn sử dụng hợp lệ.
5. Giữ tệp ở kích thước cần thiết và dùng tên mô tả tình huống.

Không giả định tệp đã an toàn chỉ vì nội dung hiển thị không có thông tin cá nhân. Metadata, tên đường dẫn, tên sheet, tên layer hoặc tên file bên trong archive cũng có thể làm lộ thông tin.

### Quản lý artifact được tạo ra

Artifact như báo cáo, ảnh đã xử lý, file export hoặc log nên được tạo trong thư mục tạm hoặc thư mục build được cấu hình riêng. Tránh ghi vào `src/test/resources`, thư mục làm việc chung hoặc thư mục chứa dữ liệu thật. CI chỉ nên lưu artifact cần thiết, giới hạn quyền tải xuống và đặt thời gian lưu phù hợp.

Nếu test thất bại và cần giữ artifact để chẩn đoán, chỉ giữ bản không chứa bí mật hoặc dữ liệu cá nhân; nếu không thể loại bỏ dữ liệu nhạy cảm, dùng kênh lưu trữ được kiểm soát và thời hạn ngắn theo chính sách tổ chức.

## 10. Dùng `.gitignore` đúng cách

Có thể bỏ qua các tệp bí mật và đầu ra cục bộ trong Git:

```gitignore
.env
.env.*
!.env.example
*.local.properties
build/test-output/
test-artifacts/
```

`.env.example` chỉ nên chứa tên biến và giá trị giả, không chứa bí mật. Quy tắc ignore không xóa một tệp đã được Git theo dõi; nếu tệp nhạy cảm đã được commit, cần thu hồi hoặc xoay vòng bí mật trước, sau đó xử lý lịch sử repository theo quy trình ứng phó sự cố của nhóm. Xóa tệp ở commit mới không làm bí mật biến mất khỏi các commit cũ.

Không ignore toàn bộ `src/test/resources` vì thư mục này có thể chứa fixture tổng hợp hợp lệ cần được version control. Chỉ ignore đầu ra sinh ra, tệp cấu hình cục bộ và bí mật.

## 11. Dọn dẹp và kiểm soát vòng đời dữ liệu

Mọi tệp hoặc tài nguyên do test tạo cần có phạm vi sở hữu và chính sách dọn dẹp:

- Dùng `@TempDir` cho thư mục tạm của JUnit.
- Dùng `try-with-resources` cho `InputStream`, `OutputStream`, `ZipFile`, `Connection` hoặc đối tượng `AutoCloseable`.
- Dùng dữ liệu riêng theo test hoặc theo lần chạy để tránh xung đột.
- Xóa dữ liệu đã ghi vào hệ thống thử nghiệm theo phạm vi được test sở hữu.
- Không xóa hoặc reset một database dùng chung nếu test không sở hữu toàn bộ dữ liệu.
- Đặt thời hạn lưu cho artifact CI và xóa bản sao dữ liệu thử nghiệm khi hết mục đích sử dụng.

Ví dụ với stream:

```java
try (InputStream input = Files.newInputStream(path)) {
    return parser.parse(input);
}
```

Nếu một test thất bại giữa chừng, cleanup vẫn cần được thực hiện. Ưu tiên `try-with-resources`, `finally` hoặc lifecycle callback phù hợp thay vì chỉ dọn dẹp ở cuối một nhánh thành công.

## 12. Chạy kiểm thử an toàn trong CI

CI thường tạo nhiều bản chạy đồng thời, vì vậy không nên để các job dùng chung một tệp đầu ra, tài khoản hoặc bản ghi cơ sở dữ liệu có thể thay đổi.

Một cấu hình thực hành tốt:

1. Unit test chạy với dữ liệu tổng hợp và không cần bí mật.
2. Integration test dùng database, bucket hoặc sandbox dành riêng cho môi trường test.
3. Thông tin xác thực được cấp từ secret manager cho đúng job và đúng nhánh cần thiết.
4. Mỗi job có thư mục tạm, mã định danh và vùng dữ liệu riêng.
5. Log và artifact được lọc bí mật trước khi lưu.
6. Artifact được giới hạn quyền truy cập và thời gian lưu.
7. Tài nguyên thử nghiệm được giải phóng sau khi job kết thúc, kể cả khi job thất bại.

Không cấp secrets cho các job chạy mã từ nguồn không đáng tin cậy, chẳng hạn pull request từ fork, trừ khi nền tảng và chính sách bảo mật đã có cơ chế bảo vệ rõ ràng. Việc kiểm thử cần bí mật phải được tách và kiểm soát quyền thực thi.

## 13. Checklist trước khi thêm tệp hoặc dữ liệu vào test

| Câu hỏi | Dấu hiệu đạt |
|---|---|
| Fixture có thực sự cần thiết không? | Tệp hoặc dữ liệu giúp kiểm tra một hành vi cụ thể |
| Có thể dùng dữ liệu tổng hợp không? | Không cần sao chép hồ sơ hoặc giao dịch thật |
| Nội dung và metadata đã được kiểm tra chưa? | Không có định danh, bí mật hoặc thông tin ngoài mục đích |
| Tệp có nhỏ và dễ hiểu không? | Tên phản ánh tình huống, định dạng và encoding rõ |
| Test có đọc fixture ổn định không? | Dùng classpath resource, không phụ thuộc working directory |
| Tệp được sửa có nằm trong thư mục tạm không? | Dùng `@TempDir` hoặc vùng riêng của test |
| Bí mật có được quản lý riêng không? | Secret manager hoặc cấu hình CI, quyền tối thiểu và có thể thu hồi |
| Log có thể làm lộ dữ liệu không? | Token, cookie và payload nhạy cảm không xuất hiện |
| Artifact có thời hạn lưu và quyền truy cập không? | Chỉ giữ những gì cần thiết trong thời gian phù hợp |
| Cleanup có chạy khi test lỗi không? | Stream, file, connection và dữ liệu thử nghiệm được giải phóng |

## 14. Quy trình thực hành trong TDD

Khi một yêu cầu cần xử lý tệp hoặc dữ liệu nhạy cảm, có thể thực hiện theo trình tự sau:

1. **Làm rõ hợp đồng:** xác định định dạng, kích thước, encoding, trường bắt buộc, dữ liệu hợp lệ và cách xử lý lỗi.
2. **Chọn fixture an toàn:** tạo dữ liệu tổng hợp hoặc tệp mẫu đã được kiểm tra; tránh bản sao production.
3. **Viết test Red:** đặt fixture trong `src/test/resources` nếu chỉ đọc, hoặc tạo dữ liệu trong `@TempDir` nếu test cần ghi/sửa.
4. **Triển khai Green:** viết phần xử lý tối thiểu để test đạt, quản lý stream và tài nguyên đúng vòng đời.
5. **Kiểm tra các biến thể:** thiếu, rỗng, sai định dạng, tệp quá lớn, nội dung hỏng và metadata bất thường theo hợp đồng.
6. **Refactor:** tách parser, validator hoặc bộ chuyển đổi khi điều đó làm mã rõ hơn; giữ fixture và test dễ đọc.
7. **Mở rộng tích hợp:** chỉ cấp thông tin xác thực thử nghiệm nếu thật sự cần gọi sandbox; giữ secrets ngoài mã và log.
8. **Xác nhận cleanup:** chạy test lặp lại và song song nếu phù hợp; kiểm tra không để lại tệp hoặc dữ liệu ngoài phạm vi.

Quản lý tệp mẫu và dữ liệu nhạy cảm tốt giúp bộ kiểm thử tái lập, dễ chia sẻ và giảm rủi ro rò rỉ. Dữ liệu tổng hợp, fixture nhỏ có mục đích, thư mục tạm do test sở hữu và bí mật được cấp riêng cho môi trường kiểm thử tạo nền tảng an toàn để tiếp tục chu trình Red–Green–Refactor.
