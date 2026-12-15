# Quản lý tệp, thư mục tạm và tài nguyên riêng cho từng kiểm thử

Kiểm thử có thao tác với hệ thống tệp thường trở nên khó lặp lại khi nhiều test dùng chung một thư mục, cùng tên tệp hoặc dữ liệu còn sót từ lần chạy trước. Một test có thể xanh khi chạy riêng nhưng thất bại khi chạy cả suite, chạy song song hoặc chạy trên CI. Nguyên nhân thường là trạng thái dùng chung: tệp cũ chưa được xóa, hai test ghi đè cùng một đường dẫn, stream chưa đóng hoặc thư mục tạm bị xóa trong khi tài nguyên vẫn đang mở.

Để kiểm thử xác định, mỗi test nên sở hữu một vùng làm việc riêng, tự tạo dữ liệu cần thiết và đóng tài nguyên mà nó mở. Trong Java với JUnit 5, `@TempDir` cung cấp thư mục tạm được tạo riêng và tự dọn sau vòng đời test. Kết hợp nó với `Path`, `Files`, `try-with-resources` và các fixture rõ ràng, ta có thể kiểm tra hành vi đọc, ghi, đổi tên, xóa và xử lý tệp mà không phụ thuộc vào máy hoặc thứ tự chạy.

Nguyên tắc cốt lõi là: **test tự chuẩn bị trạng thái, chỉ thao tác trong phạm vi được cấp, đóng tài nguyên trước khi kết thúc và không để lại trạng thái ảnh hưởng đến test khác**.

## 1. Vì sao tài nguyên dùng chung làm test không xác định?

Một test đọc `orders.csv` trong thư mục dự án có thể vô tình sử dụng dữ liệu do test khác tạo ra. Một test khác ghi đè tệp đó hoặc xóa thư mục trong khi test đầu vẫn đang đọc. Khi chạy riêng, cả hai có thể xanh; khi chạy song song, kết quả phụ thuộc lịch thực thi.

Các nguyên nhân thường gặp:

- Nhiều test cùng ghi vào một tên tệp cố định như `output.txt`.
- Test dựa vào một thư mục tạm toàn cục và không dọn dữ liệu cũ.
- Test dùng đường dẫn tương đối phụ thuộc thư mục làm việc của IDE hoặc CI.
- Stream, reader, writer hoặc file channel chưa được đóng trước khi test kết thúc.
- Một test xóa thư mục mà test khác vẫn đang sử dụng.
- Test dùng `System.getProperty("java.io.tmpdir")` rồi tự tạo tên tệp dễ trùng.
- Tệp được tạo trong `src/test/resources` hoặc thư mục mã nguồn, làm thay đổi working tree.
- Tài nguyên bên ngoài như socket hoặc server test vẫn chạy sau khi test hoàn tất.

Test xác định cần cô lập trạng thái. Nếu hai test không có quan hệ nghiệp vụ với nhau, kết quả của test A không nên phụ thuộc vào việc test B chạy trước hay sau.

## 2. Dùng `@TempDir` để cấp thư mục riêng cho test

JUnit Jupiter cung cấp annotation `@TempDir`. JUnit tạo thư mục tạm trước khi test chạy và dọn thư mục theo vòng đời của test. Có thể nhận `Path` qua tham số phương thức hoặc khai báo một field.

Cách dùng qua tham số thường làm quyền sở hữu thư mục hiện rõ ngay tại test:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Path;

class FileReportTest {

    @Test
    void writesReportIntoTestOwnedDirectory(@TempDir Path tempDir) {
        Path report = tempDir.resolve("report.txt");

        // Test chuẩn bị dữ liệu và kiểm tra file trong tempDir.
    }
}
```

Mỗi lần thực thi test nhận một thư mục tạm riêng. Không cần tự tạo tên thư mục dựa trên timestamp, số ngẫu nhiên hoặc tên test. JUnit quản lý vòng đời thư mục, nhờ đó các test có thể chạy độc lập.

Có thể dùng field instance:

```java
class FileReportTest {
    @TempDir
    Path tempDir;

    @Test
    void createsReport() {
        Path report = tempDir.resolve("report.txt");
        // ...
    }
}
```

Với field instance, JUnit cấp thư mục cho từng lần thực thi test theo vòng đời mặc định của test instance. Field static có vòng đời rộng hơn và thường chia sẻ thư mục trong phạm vi lớp test; chỉ dùng khi thật sự cần trạng thái chung và có cơ chế cô lập rõ. Với phần lớn kiểm thử tệp, tham số phương thức hoặc field instance là lựa chọn dễ hiểu hơn.

## 3. Tạo đường dẫn con bằng `Path.resolve`

Sau khi có `tempDir`, tạo các tệp và thư mục con bằng `resolve`:

```java
Path inputDir = tempDir.resolve("input");
Path outputDir = tempDir.resolve("output");
Path inputFile = inputDir.resolve("orders.csv");
Path outputFile = outputDir.resolve("summary.txt");
```

Tạo thư mục bằng `Files.createDirectories`:

```java
import java.io.IOException;
import java.nio.file.Files;

Files.createDirectories(inputDir);
Files.createDirectories(outputDir);
```

`createDirectories` tạo cả các thư mục cha còn thiếu và không lỗi nếu thư mục đã tồn tại. Nếu test cần xác nhận thư mục chỉ được tạo một lần hoặc phải báo lỗi khi tồn tại, hãy dùng API khác và mô tả hành vi đó bằng test riêng.

Không ghép đường dẫn bằng dấu gạch chéo tự viết như `tempDir + "/input/orders.csv"`. `Path.resolve` và `Path` xử lý dấu phân cách theo hệ điều hành, giúp test chạy được trên Windows, Linux và macOS.

## 4. Ví dụ đầy đủ: kiểm tra dịch vụ tạo báo cáo

Giả sử dịch vụ đọc tệp CSV và ghi báo cáo tổng hợp. Test cần tạo input trong thư mục tạm, gọi dịch vụ với các đường dẫn cụ thể rồi đọc output để kiểm tra.

```java
import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;

final class SalesReportService {

    void generate(Path inputFile, Path outputFile) throws IOException {
        List<String> lines = Files.readAllLines(inputFile, StandardCharsets.UTF_8);

        BigDecimal total = lines.stream()
            .skip(1)
            .map(line -> line.split(","))
            .map(columns -> new BigDecimal(columns[1]))
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        Files.createDirectories(outputFile.getParent());
        Files.writeString(
            outputFile,
            "total=" + total.toPlainString(),
            StandardCharsets.UTF_8
        );
    }
}
```

Đây là ví dụ tối giản để minh họa việc kiểm soát đường dẫn. Một CSV parser thực tế cần xử lý dấu phẩy nằm trong dấu nháy, dòng lỗi, header, encoding và dữ liệu không hợp lệ theo hợp đồng.

Test sử dụng `@TempDir`:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class SalesReportServiceTest {

    @Test
    void writesTotalIntoOutputFile(@TempDir Path tempDir) throws Exception {
        Path input = tempDir.resolve("input/sales.csv");
        Path output = tempDir.resolve("output/report.txt");
        Files.createDirectories(input.getParent());
        Files.writeString(
            input,
            "sku,amount\nBOOK,100.50\nPEN,20.00\n",
            StandardCharsets.UTF_8
        );

        new SalesReportService().generate(input, output);

        assertTrue(Files.exists(output));
        assertEquals(
            "total=120.50",
            Files.readString(output, StandardCharsets.UTF_8)
        );
    }
}
```

Test không cần biết JUnit đặt thư mục tạm ở đâu. Nó chỉ dùng `tempDir` được cấp, tạo input và kiểm tra output. Khi test kết thúc, JUnit dọn vùng dữ liệu này theo cấu hình cleanup. Test không sửa `src/test/resources` hoặc thư mục dự án.

## 5. Tạo tệp tạm với tên duy nhất

Nếu cần một tệp tạm không có tên cố định, dùng `Files.createTempFile` trong thư mục của test:

```java
Path temporaryFile = Files.createTempFile(
    tempDir,
    "upload-",
    ".bin"
);
```

JVM và hệ điều hành tạo tên không xung đột trong thư mục đích. Đặt tiền tố và hậu tố có ý nghĩa giúp báo cáo test dễ hiểu hơn. Vì tệp nằm dưới `tempDir`, JUnit có thể dọn cả cây thư mục sau test.

Tương tự, tạo thư mục con duy nhất:

```java
Path workDir = Files.createTempDirectory(tempDir, "job-");
```

Không nên tự tạo tên dựa trên `System.currentTimeMillis()` hoặc `Math.random()` khi API đã có khả năng tạo tên tạm an toàn. Cũng không nên tạo tệp trong thư mục tạm hệ thống rồi quên xóa; hãy đặt thư mục tạm do test sở hữu làm thư mục cha khi có thể.

## 6. Dùng thư mục riêng cho từng test và tránh trạng thái static

Một thư mục riêng giúp test có thể dùng cùng tên tệp mà không xung đột:

```java
@Test
void writesFirstScenario(@TempDir Path tempDir) throws IOException {
    Path file = tempDir.resolve("result.txt");
    Files.writeString(file, "first");
    assertEquals("first", Files.readString(file));
}

@Test
void writesSecondScenario(@TempDir Path tempDir) throws IOException {
    Path file = tempDir.resolve("result.txt");
    Files.writeString(file, "second");
    assertEquals("second", Files.readString(file));
}
```

Hai test dùng cùng tên `result.txt` nhưng nhận hai thư mục độc lập. Không cần tạo tên file khác nhau để né xung đột nếu vùng làm việc đã được cô lập.

Tránh lưu đường dẫn tạm vào field static hoặc biến toàn cục. Một test có thể ghi đè giá trị của test khác, nhất là khi JUnit chạy song song. Nếu cần chia sẻ một fixture cho nhiều test, hãy xem xét liệu các test đó có thực sự cần trạng thái chung hay không; thường nên tạo lại dữ liệu cho từng test.

## 7. Làm việc với file stream và reader/writer đúng vòng đời

Các API như `Files.lines`, `Files.list` và `Files.walk` trả về `Stream` cần được đóng. Không nên giữ stream mở sau khi test hoàn tất hoặc khi JUnit bắt đầu dọn thư mục.

Dùng `try-with-resources`:

```java
try (var lines = Files.lines(inputFile, StandardCharsets.UTF_8)) {
    long rowCount = lines.skip(1).count();
    assertEquals(2, rowCount);
}
```

Với `Files.list`:

```java
try (var entries = Files.list(tempDir)) {
    assertEquals(2, entries.count());
}
```

Với `Files.walk`:

```java
try (var paths = Files.walk(tempDir)) {
    long fileCount = paths.filter(Files::isRegularFile).count();
    assertEquals(1, fileCount);
}
```

`try-with-resources` đóng stream ngay cả khi assertion hoặc xử lý bên trong ném exception. Điều này đặc biệt quan trọng trên Windows, nơi tệp đang mở có thể không xóa hoặc đổi tên được.

Các API `Files.readString`, `Files.readAllLines`, `Files.writeString` và `Files.write` quản lý việc mở/đóng nội bộ cho lời gọi đó. Khi tự tạo `InputStream`, `OutputStream`, `BufferedReader`, `BufferedWriter` hoặc `FileChannel`, hãy dùng `try-with-resources` để thể hiện rõ quyền sở hữu và thời điểm đóng.

## 8. Phân biệt tài nguyên do test sở hữu và tài nguyên do ứng dụng sở hữu

Một test thường tạo thư mục tạm và truyền đường dẫn cho service. Khi đó, test sở hữu thư mục gốc; service có thể tạo tệp hoặc thư mục con trong phạm vi được giao. Khi service mở stream để xử lý, service phải đóng stream mà nó mở.

Hãy phân biệt:

- **Tài nguyên do test tạo và sở hữu:** `tempDir`, input fixture, file mong đợi. JUnit dọn vùng này khi test kết thúc.
- **Tài nguyên do production code mở:** stream, channel, connection hoặc lock do phương thức xử lý tệp tạo ra. Code sở hữu thao tác mở cần đóng đúng cách.
- **Tài nguyên được caller truyền vào:** nếu API nhận một `InputStream` đã mở, hợp đồng cần nói rõ service có đóng nó hay caller vẫn sở hữu. Không tự đóng tài nguyên của caller nếu API không quy định điều đó.
- **Tài nguyên có vòng đời dài hơn test:** server, executor hoặc client được chia sẻ ở cấp lớp cần được đóng trong lifecycle tương ứng.

Ví dụ, nếu một phương thức nhận `InputStream` từ caller và chỉ đọc dữ liệu, có thể quy định caller chịu trách nhiệm đóng stream. Nếu phương thức tự mở stream từ `Path`, chính phương thức phải đóng stream.

```java
byte[] readFile(Path path) throws IOException {
    try (var input = Files.newInputStream(path)) {
        return input.readAllBytes();
    }
}
```

Không nên dựa vào garbage collector để đóng tệp hoặc socket. Việc đóng phải xác định và diễn ra trước khi test hoàn tất.

## 9. Dọn tài nguyên do ứng dụng tạo bên trong thư mục test

JUnit tự dọn cây `@TempDir`, nên không cần test tự xóa toàn bộ thư mục này. Tuy nhiên, nếu đang kiểm tra hành vi dọn tệp của ứng dụng, hãy xác nhận ứng dụng chỉ xóa những gì thuộc phạm vi được giao.

Ví dụ, một service xóa các tệp `.tmp` trong thư mục làm việc:

```java
final class TemporaryFileCleaner {
    void clean(Path workDir) throws IOException {
        java.util.List<Path> entries;
        try (var stream = Files.list(workDir)) {
            entries = stream.toList();
        }

        for (Path entry : entries) {
            if (Files.isRegularFile(entry)
                    && entry.getFileName().toString().endsWith(".tmp")) {
                Files.delete(entry);
            }
        }
    }
}
```

Test tạo cả tệp cần xóa và tệp cần giữ:

```java
@Test
void removesOnlyTemporaryFilesInAssignedDirectory(@TempDir Path tempDir)
        throws IOException {
    Path temporary = Files.writeString(tempDir.resolve("upload.tmp"), "data");
    Path report = Files.writeString(tempDir.resolve("report.txt"), "keep");

    new TemporaryFileCleaner().clean(tempDir);

    assertFalse(Files.exists(temporary));
    assertTrue(Files.exists(report));
}
```

Test này xác nhận phạm vi xóa. Service không được tự suy ra thư mục gốc của hệ thống hoặc xóa thư mục cha rộng hơn `workDir`. Trong triển khai thật, cần cân nhắc symbolic link, quyền truy cập và các file đang được tiến trình khác sử dụng nếu thư mục không hoàn toàn do ứng dụng sở hữu.

## 10. Xóa cây thư mục trong test khi thật sự cần

Thông thường, để JUnit dọn `@TempDir` là đủ. Nếu test cần kiểm tra một hàm xóa thư mục con hoặc phải dọn tài nguyên trước khi tiếp tục cùng test, có thể dùng `Files.walk` và xóa từ sâu lên nông:

```java
static void deleteTree(Path root) throws IOException {
    if (!Files.exists(root)) {
        return;
    }

    java.util.List<Path> paths;
    try (var walk = Files.walk(root)) {
        paths = walk.sorted(java.util.Comparator.reverseOrder()).toList();
    }

    for (Path path : paths) {
        Files.deleteIfExists(path);
    }
}
```

`Files.walk` đi qua các thư mục con; sắp xếp đường dẫn theo thứ tự đảo ngược để xóa tệp trước rồi mới xóa thư mục cha. Danh sách đường dẫn được thu thập trước khi đóng stream, sau đó mới xóa để không giữ directory stream mở trong lúc thay đổi cây thư mục. Cách này phù hợp với cây thư mục tạm nhỏ; nếu xử lý cây rất lớn, cần cân nhắc chiến lược duyệt và xóa phù hợp với filesystem.

Chỉ gọi helper này với một đường dẫn mà test sở hữu rõ ràng. Trước khi xóa đệ quy, hãy kiểm tra đường dẫn nằm bên dưới `tempDir` mong đợi. Không truyền một đường dẫn tùy ý từ dữ liệu test vào hàm xóa mà không xác thực phạm vi.

Nếu đang test chính hàm `deleteTree`, không dùng nó để xóa `tempDir` trước khi các assertion khác cần dữ liệu hoàn tất. Tạo một thư mục con như `tempDir.resolve("to-delete")` để giới hạn phạm vi kiểm tra.

## 11. Không để đường dẫn tương đối phụ thuộc working directory

Đường dẫn như `new File("data/input.csv")` được diễn giải tương đối với working directory của tiến trình. IDE, Gradle, Maven và CI có thể chạy test từ thư mục khác nhau. Kết quả là test có thể đọc nhầm file hoặc không tìm thấy dữ liệu.

Với dữ liệu test tạo lúc chạy, dùng `tempDir.resolve(...)`. Với fixture tĩnh được đóng gói trong classpath, dùng resource API:

```java
try (var input = getClass().getResourceAsStream("/fixtures/orders.csv")) {
    assertNotNull(input);
    // Đọc dữ liệu fixture.
}
```

Không ghi output vào classpath hoặc `src/test/resources`. Resource trong classpath có thể nằm bên trong JAR hoặc thư mục build không thể ghi. Hãy đọc fixture từ classpath và ghi kết quả vào `@TempDir`.

Nếu production code nhận `Path`, truyền đường dẫn tuyệt đối nằm dưới thư mục tạm. Điều này làm test độc lập với working directory và giúp phạm vi dữ liệu rõ ràng.

## 12. Bảo vệ phạm vi đường dẫn khi dữ liệu có tên do người dùng cung cấp

Một test có thể kiểm tra service tạo file từ tên do caller truyền vào. Không nên nối chuỗi tên đó trực tiếp vào thư mục đích mà không kiểm tra traversal.

Ví dụ, tên `../../outside.txt` có thể thoát khỏi thư mục làm việc nếu được resolve một cách thiếu kiểm soát. Một cách kiểm tra cơ bản là chuẩn hóa đường dẫn và xác nhận nó vẫn nằm bên dưới thư mục gốc:

```java
static Path resolveInside(Path root, String fileName) {
    Path normalizedRoot = root.toAbsolutePath().normalize();
    Path candidate = normalizedRoot.resolve(fileName).normalize();

    if (!candidate.startsWith(normalizedRoot)) {
        throw new IllegalArgumentException("path escapes working directory");
    }

    return candidate;
}
```

Test cho đường dẫn hợp lệ và traversal:

```java
@Test
void rejectsPathThatEscapesAssignedDirectory(@TempDir Path tempDir) {
    assertThrows(
        IllegalArgumentException.class,
        () -> resolveInside(tempDir, "../outside.txt")
    );
}
```

Đây là kiểm tra đường dẫn cơ bản. Với môi trường có symbolic link hoặc thư mục do bên khác kiểm soát, `normalize` và `startsWith` không tự giải quyết mọi race condition hoặc symlink traversal. Nếu rủi ro đó nằm trong phạm vi sản phẩm, cần dùng cách mở file và kiểm tra filesystem phù hợp với hệ điều hành, quyền truy cập và threat model. Không tự mở rộng mọi bài test tệp thành kiểm thử bảo mật nếu yêu cầu không liên quan.

## 13. Kiểm tra xử lý lỗi mà không làm rò rỉ tài nguyên

Tài nguyên phải được đóng ngay cả khi xử lý thất bại. `try-with-resources` giúp bảo đảm điều này. Có thể viết test để xác nhận service báo lỗi khi input không tồn tại hoặc output không thể ghi, đồng thời không để trạng thái tạm ngoài ý muốn.

Ví dụ:

```java
@Test
void reportsMissingInputFile(@TempDir Path tempDir) {
    Path missing = tempDir.resolve("missing.csv");
    Path output = tempDir.resolve("report.txt");

    assertThrows(
        IOException.class,
        () -> new SalesReportService().generate(missing, output)
    );

    assertFalse(Files.exists(output));
}
```

Test này giả định service không tạo output nếu không đọc được input. Nếu hợp đồng cho phép tạo file rỗng hoặc ghi trạng thái lỗi, assertion phải phản ánh đúng hành vi đã thống nhất. Không nên bắt mọi exception rồi chỉ kiểm tra rằng “có lỗi”; xác nhận đúng loại lỗi hoặc kết quả mà caller cần xử lý.

Khi test khóa file hoặc xử lý lỗi đóng stream, hãy thiết kế một ranh giới có thể điều khiển như `InputStream` được truyền vào. Không cố tạo lỗi đóng tài nguyên bằng cách dựa vào hành vi không ổn định của filesystem.

## 14. Kiểm thử nhiều test chạy song song

JUnit có thể được cấu hình chạy test song song. Khi đó, mỗi test cần thư mục và dữ liệu riêng. `@TempDir` theo phương thức giúp tách đường dẫn, nhưng không tự bảo vệ trạng thái toàn cục khác như biến static, port cố định, tên database dùng chung hoặc singleton cache.

Để tránh tranh chấp:

- Không dùng một đường dẫn tuyệt đối cố định trong thư mục hệ thống cho mọi test.
- Không chia sẻ một `Path` mutable hoặc tên file chung qua static field.
- Mỗi test tạo dữ liệu riêng trong `tempDir` của nó.
- Đóng stream và channel trước khi assertion cuối hoặc trước khi test kết thúc.
- Nếu test dùng một tài nguyên có tên toàn cục, cấp tên duy nhất hoặc tắt song song cho đúng nhóm test có lý do.
- Không dùng chung thư mục giữa các test chỉ để tiết kiệm vài thao tác tạo file.

Một test sử dụng `@TempDir` không cần khóa đồng bộ chỉ để ghi `report.txt`, vì mỗi test có thư mục riêng. Nếu production code ghi vào một thư mục dùng chung thực sự, hãy kiểm thử chính sách đồng thời đó ở test tích hợp riêng, với dữ liệu và điều kiện đồng bộ có kiểm soát.

## 15. Sử dụng `@BeforeEach` và fixture đúng phạm vi

Nếu nhiều test trong cùng lớp cần tạo cấu trúc thư mục nền, có thể dùng `@BeforeEach`:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

class ImportServiceTest {
    @TempDir
    Path tempDir;

    Path inputDir;

    @BeforeEach
    void prepareInputDirectory() throws IOException {
        inputDir = Files.createDirectories(tempDir.resolve("input"));
    }

    @Test
    void importsCsv() throws IOException {
        Path csv = inputDir.resolve("orders.csv");
        Files.writeString(csv, "id,total\norder-1,100\n");
        // Gọi service và kiểm tra kết quả.
    }
}
```

`@BeforeEach` chạy trước từng test, vì vậy dữ liệu được chuẩn bị lại cho mỗi lần. Không nên chuyển việc tạo dữ liệu phụ thuộc test sang `@BeforeAll` và một thư mục static dùng chung nếu điều đó làm các test thay đổi cùng trạng thái.

Nếu mỗi test cần một cấu trúc khác nhau, tạo dữ liệu ngay trong test thường dễ đọc hơn một `@BeforeEach` quá lớn. Setup chung chỉ nên chứa phần nền thực sự giống nhau và không che giấu điều kiện chính.

## 16. Cấu hình cleanup và điều tra lỗi

Theo mặc định, JUnit dọn thư mục tạm sau vòng đời của test. Một số phiên bản JUnit Jupiter cho phép điều chỉnh chế độ cleanup để giữ lại thư mục khi test thất bại hoặc không tự xóa. API và các giá trị hỗ trợ phụ thuộc phiên bản JUnit đang dùng; hãy kiểm tra tài liệu đúng phiên bản trước khi cấu hình.

Giữ thư mục khi test thất bại có thể hữu ích để điều tra file output sai, nhưng không nên để thư mục tồn tại vô thời hạn trên CI. Nếu bật chế độ giữ lại:

- Chỉ áp dụng cho nhóm test cần chẩn đoán.
- Ghi log đường dẫn thư mục tạm khi test thất bại.
- Có chính sách dọn thư mục cũ sau khi thu thập artifact.
- Không ghi dữ liệu nhạy cảm hoặc thông tin xác thực vào file tạm có thể được lưu trong CI artifact.
- Bảo đảm các lần chạy mới vẫn dùng thư mục riêng.

Không cần tự viết hook cleanup phức tạp nếu `@TempDir` đã đáp ứng vòng đời. Hãy ưu tiên cơ chế JUnit trước khi thêm listener hoặc extension riêng.

## 17. Tổ chức fixture tĩnh và fixture được tạo lúc chạy

Không phải mọi dữ liệu đều cần tạo bằng code. Fixture tĩnh như một file CSV mẫu, JSON nhỏ hoặc chứng thư giả có thể nằm trong `src/test/resources`. Test đọc chúng qua classpath và không chỉnh sửa nội dung gốc.

Nếu production code cần một file có thể sửa, hãy sao chép fixture vào `tempDir` trước:

```java
Path source = Path.of(
    getClass().getResource("/fixtures/orders.csv").toURI()
);
Path workingCopy = tempDir.resolve("orders.csv");
Files.copy(source, workingCopy);
```

Trong dự án đóng gói resource trong JAR, chuyển URL resource sang `Path` không phải lúc nào cũng hợp lệ vì resource có thể không nằm trên filesystem thông thường. Cách tổng quát hơn là đọc resource dưới dạng `InputStream` rồi ghi ra file tạm:

```java
try (var input = getClass().getResourceAsStream("/fixtures/orders.csv")) {
    if (input == null) {
        throw new IllegalStateException("fixture not found");
    }
    Files.copy(input, tempDir.resolve("orders.csv"));
}
```

Cách này hoạt động cả khi resource nằm trong JAR. Tệp nguồn vẫn bất biến; test chỉ thao tác trên bản sao riêng.

## 18. Kiểm tra resource không phải file bằng `AutoCloseable`

Nguyên tắc vòng đời cũng áp dụng cho tài nguyên không phải tệp: HTTP response body, database connection, server test, executor hoặc watcher. Nếu API cung cấp `AutoCloseable`, hãy đóng bằng `try-with-resources` hoặc lifecycle hook phù hợp.

Ví dụ với `Files.newBufferedReader`:

```java
try (var reader = Files.newBufferedReader(inputFile, StandardCharsets.UTF_8)) {
    String firstLine = reader.readLine();
    assertEquals("sku,amount", firstLine);
}
```

Ví dụ với `ExecutorService` trong test bất đồng bộ cần gọi `shutdown` và chờ kết thúc có giới hạn. Không để thread nền còn chạy sau khi JUnit dọn thư mục mà thread đó đang sử dụng. Nếu test tạo watcher theo dõi thư mục, hãy đóng watcher và dừng worker trước khi test kết thúc.

Không nên mở tài nguyên ở constructor của test class rồi quên đóng. Nếu tài nguyên sống qua nhiều test, hãy gắn nó với `@BeforeAll`/`@AfterAll` hoặc một JUnit extension có trách nhiệm đóng rõ ràng. Nếu chỉ phục vụ một test, tạo và đóng ngay trong test thường an toàn hơn.

## 19. Các lỗi thường gặp khi quản lý tài nguyên kiểm thử

- **Dùng thư mục chung:** test phụ thuộc thứ tự chạy hoặc ghi đè dữ liệu của nhau.
- **Ghi vào thư mục dự án:** tạo file rác trong working tree và có thể làm CI khác môi trường local.
- **Tự tạo tên tạm bằng timestamp:** vẫn có thể trùng và không cần thiết khi `Files.createTempFile` đã có sẵn.
- **Không đóng stream:** file bị khóa, không thể xóa hoặc tài nguyên hệ thống bị cạn.
- **Dùng `Files.lines` mà không đóng stream:** bỏ sót vòng đời của stream gắn với file handle.
- **Xóa thư mục quá rộng:** một test có thể xóa dữ liệu không thuộc quyền sở hữu của nó.
- **Chia sẻ `@TempDir` qua static field:** nhiều test có thể thao tác cùng một vùng dữ liệu.
- **Dựa vào working directory:** test chạy khác nhau giữa IDE và CI.
- **Dùng fixture classpath để ghi output:** resource có thể chỉ đọc hoặc nằm trong JAR.
- **Để thread hoặc watcher chạy nền:** tài nguyên tiếp tục được sử dụng sau khi test kết thúc.
- **Bỏ qua lỗi cleanup:** file handle chưa đóng có thể chỉ làm test thất bại trên một số hệ điều hành.
- **Giữ lại mọi thư mục lỗi:** thư mục tạm tích lũy và có thể chứa dữ liệu nhạy cảm.

## 20. Quy trình TDD cho chức năng thao tác tệp

Khi phát triển một chức năng đọc/ghi tệp, có thể thực hiện theo trình tự:

1. **Mô tả hành vi:** file nào được đọc, file nào được tạo, nội dung và trạng thái mong đợi là gì?
2. **Cấp vùng làm việc riêng:** dùng `@TempDir` và tạo đường dẫn bằng `resolve`.
3. **Viết test Red:** tạo input trong vùng tạm, gọi API công khai và xác nhận kết quả chưa đúng hoặc file chưa được tạo.
4. **Triển khai Green:** viết mã tối thiểu để đáp ứng test, mở tài nguyên và đóng đúng vòng đời.
5. **Bổ sung trường hợp lỗi:** file không tồn tại, thư mục output chưa có, dữ liệu không hợp lệ hoặc quyền ghi bị từ chối khi có thể mô phỏng ổn định.
6. **Kiểm tra phạm vi:** xác nhận service chỉ đọc/ghi/xóa trong thư mục được giao và không ảnh hưởng fixture gốc.
7. **Kiểm tra độc lập:** chạy test riêng, chạy cả lớp và chạy song song nếu dự án bật chế độ này.
8. **Refactor:** gom helper tạo fixture khi có lặp lại, giữ dữ liệu quan trọng hiển thị và loại bỏ trạng thái dùng chung.
9. **Xác nhận cleanup:** bảo đảm stream, channel, watcher và thread được đóng trước khi thư mục tạm bị dọn.

```mermaid
flowchart TD
    A[Định nghĩa hành vi file] --> B[Nhận @TempDir riêng]
    B --> C[Tạo input và đường dẫn]
    C --> D[Viết test Red]
    D --> E[Triển khai đọc/ghi tối thiểu]
    E --> F[Đóng mọi tài nguyên đã mở]
    F --> G[Chạy test và xác nhận output]
    G --> H[Thêm test lỗi và phạm vi]
    H --> I[Refactor fixture và chạy hồi quy]
    I --> J[JUnit dọn thư mục tạm]
```

## 21. Checklist review test có dùng file và tài nguyên

Trước khi hoàn tất test, hãy kiểm tra:

- [ ] Mỗi test có thư mục làm việc riêng bằng `@TempDir` hoặc fixture cô lập tương đương không?
- [ ] Đường dẫn con được tạo bằng `Path.resolve` thay vì nối chuỗi phụ thuộc hệ điều hành không?
- [ ] Test chỉ ghi output vào vùng tạm do nó sở hữu không?
- [ ] Fixture tĩnh được đọc từ classpath và không bị sửa trực tiếp không?
- [ ] File name do caller cung cấp có được kiểm tra phạm vi nếu cần không?
- [ ] Mọi `InputStream`, `Reader`, `Writer`, `Stream` từ `Files.lines/list/walk` và `FileChannel` đều được đóng không?
- [ ] Tài nguyên do test mở được đóng trước khi JUnit dọn thư mục không?
- [ ] Test không chia sẻ đường dẫn hoặc trạng thái mutable qua static field không?
- [ ] Test có thể chạy riêng, chạy theo suite và chạy song song mà không xung đột không?
- [ ] Hàm dọn tệp chỉ xóa trong phạm vi mà test hoặc ứng dụng sở hữu không?
- [ ] Lỗi setup và lỗi hành vi được phân biệt rõ trong assertion không?
- [ ] Chính sách giữ lại thư mục khi thất bại có giới hạn và có cleanup không?

Quản lý tệp, thư mục tạm và tài nguyên riêng cho từng test giúp loại bỏ phụ thuộc vào thứ tự chạy, môi trường và trạng thái còn sót. `@TempDir` cung cấp vùng làm việc cô lập; `Path.resolve` tạo đường dẫn di động; `try-with-resources` bảo đảm đóng stream và channel; còn fixture rõ ràng giúp test dễ đọc. Khi mỗi test chỉ thao tác trong phạm vi nó sở hữu và kết thúc với mọi tài nguyên đã đóng, bộ kiểm thử sẽ ổn định hơn trên máy phát triển, CI và khi chạy song song.
