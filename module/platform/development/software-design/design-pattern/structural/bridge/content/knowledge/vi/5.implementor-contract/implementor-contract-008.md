# Tách hợp đồng theo năng lực khi một interface buộc nhiều implementation có phương thức rỗng

## Vấn đề của một Implementor interface quá rộng

Trong Bridge, Abstraction giữ tham chiếu đến Implementor và ủy quyền công việc qua hợp đồng đó. Hợp đồng cần mô tả những thao tác mà Abstraction thực sự cần. Nếu một interface gom quá nhiều năng lực tùy chọn, một số Concrete Implementor sẽ bị buộc phải cung cấp phương thức mà chúng không hỗ trợ.

Hãy xét hệ thống thiết bị văn phòng có máy in cơ bản, máy quét và máy đa chức năng. Một interface rộng có thể trông như sau:

```java
interface OfficeDevice {
    void print(Document document);
    ScanResult scan(ScanSettings settings);
    void sendFax(FaxDocument document);
    void staple(int numberOfPages);
}
```

Máy in cơ bản chỉ in được. Nếu nó phải triển khai `OfficeDevice`, các phương thức quét, fax và đóng ghim có thể bị viết thành phương thức rỗng hoặc ném `UnsupportedOperationException`:

```java
final class BasicPrinter implements OfficeDevice {
    @Override
    public void print(Document document) {
        System.out.println("Printing " + document.name());
    }

    @Override
    public ScanResult scan(ScanSettings settings) {
        return null; // Không hỗ trợ quét.
    }

    @Override
    public void sendFax(FaxDocument document) {
        // Không làm gì.
    }

    @Override
    public void staple(int numberOfPages) {
        throw new UnsupportedOperationException("Khong ho tro dong ghim");
    }
}
```

Kiểu dữ liệu tuy thống nhất nhưng hợp đồng đã nói sai về khả năng của `BasicPrinter`. Client nhìn vào interface có thể tưởng rằng mọi thiết bị đều quét, fax và đóng ghim được. Khi gọi một thao tác, nó mới phát hiện một số implementation không có năng lực đó.

Những dấu hiệu thường gặp của vấn đề này:

- Nhiều lớp có phương thức rỗng chỉ để hoàn tất việc triển khai interface.
- Phương thức luôn trả `null`, `false` hoặc giá trị giả để biểu thị không hỗ trợ.
- Nhiều phương thức ném `UnsupportedOperationException` trong các lớp không có năng lực tương ứng.
- Client phải kiểm tra loại thiết bị hoặc cờ `supportsScan`, `supportsFax` trước khi gọi.
- Thêm một loại thiết bị mới khiến nhiều lớp phải sửa dù chúng không liên quan đến năng lực mới.

Đây là dấu hiệu interface đang gộp nhiều hợp đồng độc lập. Trong Bridge, điều đó làm mất lợi ích thay thế Concrete Implementor: Abstraction không thể tin rằng đối tượng được tiêm vào thực sự đáp ứng mọi thao tác mà interface hứa hẹn.

## Tách hợp đồng theo năng lực

Thay vì một interface lớn, hãy tạo các interface nhỏ theo nhóm hành vi có ý nghĩa và có thể được hỗ trợ độc lập:

```java
interface PrintImplementor {
    void print(Document document);
}

interface ScanImplementor {
    ScanResult scan(ScanSettings settings);
}

interface FaxImplementor {
    void sendFax(FaxDocument document);
}

interface StapleImplementor {
    void staple(int numberOfPages);
}
```

Mỗi interface biểu diễn một năng lực cụ thể. Máy in cơ bản chỉ triển khai `PrintImplementor`; máy quét chỉ triển khai `ScanImplementor`; máy đa chức năng có thể triển khai nhiều interface. Không có lớp nào phải khai báo một phương thức mà nó không thể thực hiện.

```mermaid
classDiagram
    class PrintImplementor {
        <<interface>>
        +print(document)
    }
    class ScanImplementor {
        <<interface>>
        +scan(settings) ScanResult
    }
    class FaxImplementor {
        <<interface>>
        +sendFax(document)
    }
    class BasicPrinter
    class OfficeMfp

    PrintImplementor <|.. BasicPrinter
    PrintImplementor <|.. OfficeMfp
    ScanImplementor <|.. OfficeMfp
    FaxImplementor <|.. OfficeMfp
```

Abstraction chỉ phụ thuộc vào năng lực mà thao tác cấp cao của nó cần. `PrintService` nhận `PrintImplementor`; `ScanService` nhận `ScanImplementor`. Vì vậy, máy in cơ bản có thể dùng với dịch vụ in mà không cần giả vờ hỗ trợ quét.

## Ví dụ Java hoàn chỉnh

Ví dụ dưới đây gom các kiểu vào một lớp bao ngoài để có thể lưu thành `BridgeCapabilityContractDemo.java`. Nó dùng Java 16 trở lên cho `record`.

```java
import java.util.Objects;

public class BridgeCapabilityContractDemo {
    record Document(String name, String content) {}
    record ScanSettings(int dpi, boolean color) {}
    record ScanResult(String fileName, int dpi) {}
    record FaxDocument(String recipient, String content) {}

    // Các hợp đồng được tách theo năng lực.
    interface PrintImplementor {
        void print(Document document);
    }

    interface ScanImplementor {
        ScanResult scan(ScanSettings settings);
    }

    interface FaxImplementor {
        void sendFax(FaxDocument document);
    }

    // Năng lực in hai mặt bao gồm khả năng in cơ bản.
    interface DuplexPrintImplementor extends PrintImplementor {
        void printDuplex(Document document);
    }

    // Concrete Implementor chỉ hỗ trợ in cơ bản.
    static final class BasicPrinter implements PrintImplementor {
        @Override
        public void print(Document document) {
            Objects.requireNonNull(document, "document");
            System.out.println("Basic printer: " + document.name());
        }
    }

    // Máy đa chức năng hỗ trợ in hai mặt, quét và fax.
    static final class OfficeMfp
            implements DuplexPrintImplementor, ScanImplementor, FaxImplementor {

        @Override
        public void print(Document document) {
            System.out.println("MFP print: " + document.name());
        }

        @Override
        public void printDuplex(Document document) {
            System.out.println("MFP duplex print: " + document.name());
        }

        @Override
        public ScanResult scan(ScanSettings settings) {
            System.out.println("MFP scan at " + settings.dpi() + " dpi");
            return new ScanResult("scan-result.pdf", settings.dpi());
        }

        @Override
        public void sendFax(FaxDocument document) {
            System.out.println("MFP fax to " + document.recipient());
        }
    }

    // Abstraction: API cấp cao chỉ cần năng lực in cơ bản.
    static class PrintService {
        private final PrintImplementor printer;

        PrintService(PrintImplementor printer) {
            this.printer = Objects.requireNonNull(printer, "printer");
        }

        public void print(Document document) {
            Objects.requireNonNull(document, "document");
            printer.print(document);
        }
    }

    // Refined Abstraction yêu cầu hợp đồng có năng lực in hai mặt.
    static final class DuplexPrintService extends PrintService {
        private final DuplexPrintImplementor duplexPrinter;

        DuplexPrintService(DuplexPrintImplementor printer) {
            super(printer);
            this.duplexPrinter = printer;
        }

        public void printDuplex(Document document) {
            Objects.requireNonNull(document, "document");
            duplexPrinter.printDuplex(document);
        }
    }

    // Một Abstraction khác chỉ cần năng lực quét.
    static final class ScanService {
        private final ScanImplementor scanner;

        ScanService(ScanImplementor scanner) {
            this.scanner = Objects.requireNonNull(scanner, "scanner");
        }

        public ScanResult scan(int dpi, boolean color) {
            if (dpi <= 0) {
                throw new IllegalArgumentException("dpi phai lon hon 0");
            }
            return scanner.scan(new ScanSettings(dpi, color));
        }
    }

    static final class FaxService {
        private final FaxImplementor faxMachine;

        FaxService(FaxImplementor faxMachine) {
            this.faxMachine = Objects.requireNonNull(faxMachine, "faxMachine");
        }

        public void send(String recipient, String content) {
            faxMachine.sendFax(new FaxDocument(recipient, content));
        }
    }

    public static void main(String[] args) {
        Document document = new Document("Bao-cao.pdf", "Noi dung bao cao");

        // Máy in cơ bản đáp ứng hợp đồng in, không phải hỗ trợ các năng lực khác.
        PrintService basicPrint = new PrintService(new BasicPrinter());
        basicPrint.print(document);

        // Cùng một máy đa chức năng có thể được nhìn qua các hợp đồng khác nhau.
        OfficeMfp mfp = new OfficeMfp();
        DuplexPrintService duplexPrint = new DuplexPrintService(mfp);
        ScanService scan = new ScanService(mfp);
        FaxService fax = new FaxService(mfp);

        duplexPrint.print(document);
        duplexPrint.printDuplex(document);
        System.out.println(scan.scan(300, true));
        fax.send("0900000000", "Tai lieu da duoc gui");
    }
}
```

Điểm cần quan sát là `BasicPrinter` chỉ triển khai `PrintImplementor`. Trình biên dịch bảo đảm rằng `PrintService` có thể sử dụng nó để in. `DuplexPrintService` yêu cầu `DuplexPrintImplementor`, nên không thể vô tình nhận một máy in cơ bản không hỗ trợ in hai mặt. `ScanService` và `FaxService` cũng chỉ nhận đúng năng lực mà chúng sử dụng.

`OfficeMfp` có thể được truyền vào nhiều Abstraction khác nhau vì nó triển khai nhiều hợp đồng. Đây là cách một Concrete Implementor cung cấp nhiều năng lực mà không bắt mọi Concrete Implementor khác phải cung cấp chúng.

## Khi một Abstraction cần nhiều năng lực

Đôi khi một hành vi cấp cao thật sự cần kết hợp nhiều năng lực. Ví dụ, quy trình số hóa tài liệu cần quét trang rồi in bản sao. Có hai cách thiết kế phù hợp tùy quan hệ giữa các năng lực.

**Cách thứ nhất: tiêm riêng từng Implementor.** Dùng cách này khi máy quét và máy in có thể là hai thiết bị độc lập:

```java
final class CopyService {
    private final ScanImplementor scanner;
    private final PrintImplementor printer;

    CopyService(ScanImplementor scanner, PrintImplementor printer) {
        this.scanner = Objects.requireNonNull(scanner);
        this.printer = Objects.requireNonNull(printer);
    }

    void copy() {
        ScanResult scan = scanner.scan(new ScanSettings(300, false));
        Document copy = new Document(scan.fileName(), "Scanned content");
        printer.print(copy);
    }
}
```

Abstraction nắm quy trình sao chép; mỗi Implementor chịu trách nhiệm cho một năng lực. Hai thiết bị có thể được thay thế độc lập.

**Cách thứ hai: tạo hợp đồng kết hợp khi năng lực luôn đi cùng nhau trong một vai trò.** Một interface tổng hợp có thể mở rộng các interface nhỏ:

```java
interface ScanAndPrintImplementor
        extends ScanImplementor, PrintImplementor {
}
```

Một Abstraction cần cả hai năng lực có thể nhận `ScanAndPrintImplementor`. Hợp đồng tổng hợp không buộc `BasicPrinter` triển khai quét; nó chỉ được thực hiện bởi các Concrete Implementor thực sự có cả hai khả năng.

Không nên tạo interface tổng hợp cho mọi tổ hợp có thể tưởng tượng. Chỉ tạo nó khi client hoặc Abstraction thực sự cần các năng lực đó cùng nhau và tổ hợp có ý nghĩa trong miền nghiệp vụ.

## Cách quyết định một phương thức thuộc hợp đồng nào

Khi xem xét một phương thức, hãy đặt các câu hỏi sau:

1. **Mọi implementation của hợp đồng này có thể thực hiện phương thức theo cùng một ý nghĩa không?** Nếu có, phương thức có thể thuộc hợp đồng chung.
2. **Phương thức có thể vắng mặt ở một số implementation hợp lệ không?** Nếu có, hãy cân nhắc tách nó thành interface năng lực riêng.
3. **Abstraction hiện tại có thực sự gọi phương thức đó không?** Nếu không, đừng thêm nó vào hợp đồng chỉ vì một implementation tình cờ có khả năng đó.
4. **Năng lực có một nhóm thao tác gắn kết không?** Nếu có, giữ các thao tác liên quan trong cùng một interface để client không phải ghép các mảnh rời rạc.
5. **Nhiều năng lực có luôn cần cùng nhau không?** Nếu có, cân nhắc interface tổng hợp dành cho đúng nhóm client đó.

Ví dụ, `print(Document)` là hợp đồng chung của mọi máy in có khả năng in. `printDuplex(Document)` chỉ thuộc về máy có in hai mặt. `scan(ScanSettings)` thuộc về năng lực quét. Việc ba thao tác đều liên quan đến giấy không có nghĩa chúng phải nằm trong cùng một interface.

## Phân biệt phương thức tùy chọn với hành vi mặc định hợp lệ

Không phải mọi phương thức có triển khai mặc định đều là thiết kế xấu. Một phương thức mặc định hợp lý khi nó có ý nghĩa và bảo đảm hợp đồng cho tất cả implementation. Ví dụ, một interface có thể cung cấp `printAll(List<Document>)` bằng cách lặp và gọi `print()`:

```java
interface PrintImplementor {
    void print(Document document);

    default void printAll(java.util.List<Document> documents) {
        for (Document document : documents) {
            print(document);
        }
    }
}
```

`printAll()` có ngữ nghĩa hợp lệ cho mọi máy in vì nó được xây dựng từ thao tác bắt buộc `print()`. Ngược lại, một `default scan()` trả về `null` hoặc một `default sendFax()` không làm gì chỉ che giấu việc một số implementation không có năng lực đó.

Ném `UnsupportedOperationException` cũng không tự động làm hợp đồng trở nên tốt. Nếu thao tác là tùy chọn theo bản chất miền nghiệp vụ, hãy biểu diễn tùy chọn đó bằng một capability interface riêng để client có thể phụ thuộc đúng năng lực ngay từ thời điểm biên dịch.

## Tiến hóa hợp đồng mà không phá vỡ các implementation

Khi hệ thống đã có nhiều Concrete Implementor, thêm một phương thức trừu tượng vào interface lớn có thể buộc tất cả lớp triển khai phải sửa. Trước khi mở rộng hợp đồng, hãy xác định phương thức mới là:

- **Năng lực bắt buộc:** mọi implementation hợp lệ đều phải hỗ trợ; khi đó thêm vào hợp đồng cốt lõi và cập nhật tất cả implementation là thay đổi có chủ đích.
- **Năng lực tùy chọn:** chỉ một số implementation hỗ trợ; khi đó tạo interface năng lực mới và để các lớp có khả năng triển khai nó.
- **Tiện ích có thể suy ra:** mọi implementation có thể nhận được hành vi từ các thao tác cũ; khi đó có thể dùng `default` method với ngữ nghĩa nhất quán.

Nếu cần dùng thư viện cũ có API khác với capability interface mới, một Adapter có thể chuyển đổi API đó. Adapter giúp tích hợp thành phần hiện có; nó không nên được dùng để giả vờ rằng một thiết bị không hỗ trợ quét lại có khả năng quét.

## Kiểm thử hợp đồng theo năng lực

Mỗi capability interface nên có bộ kiểm thử tập trung vào các quy tắc mà mọi implementation phải tuân thủ. Có thể tạo fake hoặc contract test dùng chung để xác nhận:

- `PrintImplementor` nhận tài liệu hợp lệ và báo lỗi theo quy ước khi không thể in.
- `ScanImplementor` trả kết quả có định dạng và metadata theo hợp đồng.
- `DuplexPrintImplementor` thực hiện in hai mặt theo đúng thứ tự trang đã quy định.
- `FaxImplementor` xử lý người nhận không hợp lệ và lỗi gửi theo cùng quy ước.
- Abstraction chỉ gọi những thao tác nằm trong capability mà constructor đã yêu cầu.

Đối với máy đa chức năng, chạy bộ kiểm thử của từng capability mà nó triển khai. Đối với máy in cơ bản, chỉ cần chạy bộ kiểm thử in. Không có bài kiểm thử giả tạo cho thao tác quét trên một implementation không khai báo khả năng quét.

Một kiểm thử thiết kế hữu ích là thử truyền `BasicPrinter` vào `DuplexPrintService`. Mã phải không biên dịch vì kiểu `BasicPrinter` không đáp ứng `DuplexPrintImplementor`. Ràng buộc ở cấp kiểu giúp phát hiện lỗi cấu hình trước khi chạy chương trình.

## Những lỗi thiết kế thường gặp

- **Một interface chứa mọi tính năng của sản phẩm:** các implementation đơn giản bị buộc tạo phương thức rỗng hoặc giả.
- **Tách interface theo từng phương thức đơn lẻ một cách máy móc:** các thao tác thuộc cùng một năng lực bị chia vụn, khiến client phải phụ thuộc vào quá nhiều kiểu nhỏ không có ý nghĩa riêng.
- **Dùng cờ boolean để dò khả năng:** `supportsScan()` rồi mới gọi `scan()` tạo ra giao thức kiểm tra trước khi gọi và vẫn có thể sai nếu trạng thái thay đổi.
- **Dùng giá trị giả để biểu thị không hỗ trợ:** `null`, chuỗi rỗng hoặc `false` làm mơ hồ giữa kết quả hợp lệ và năng lực vắng mặt.
- **Dùng default method rỗng để giữ tương thích:** mã biên dịch được nhưng hợp đồng không còn bảo đảm hành vi.
- **Tạo interface tổng hợp quá rộng:** nhóm các năng lực chỉ vì một số sản phẩm hiện tại có chung chúng, dù các client cần từng năng lực riêng.

## Ghi nhớ

Hợp đồng Implementor là ranh giới mà Abstraction tin cậy để ủy quyền. Giữ hợp đồng cốt lõi nhỏ và có ngữ nghĩa mà mọi implementation đều thực hiện được. Đưa các khả năng tùy chọn vào capability interface riêng; chỉ tạo hợp đồng tổng hợp khi một Abstraction thực sự cần nhiều năng lực cùng lúc. Cách tách này giúp máy in cơ bản, máy quét và máy đa chức năng chỉ cam kết những hành vi chúng hỗ trợ, đồng thời cho phép Bridge kết hợp các biến thể mà không phải duy trì phương thức rỗng hoặc kiểm tra loại lớp cụ thể.
