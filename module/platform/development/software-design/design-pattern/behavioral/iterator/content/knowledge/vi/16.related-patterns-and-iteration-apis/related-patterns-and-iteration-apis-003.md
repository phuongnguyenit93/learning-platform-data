# Iterator và Visitor khi tách phép xử lý khỏi cấu trúc phần tử

Trong chương **Quan hệ với mẫu thiết kế và API duyệt khác** của module `SOFTWARE_DESIGN_DESIGN_PATTERN_BEHAVIORAL_ITERATOR`, ta tìm hiểu cách kết hợp hai mẫu Iterator và Visitor để tách hai mối quan tâm: **đi qua các phần tử theo thứ tự nào** và **thực hiện thao tác gì trên từng phần tử**. Iterator cung cấp phần tử kế tiếp theo một quy tắc duyệt; Visitor biểu diễn một phép xử lý có thể thay đổi mà không phải đặt toàn bộ logic xử lý vào cấu trúc phần tử.

Hai mẫu này giải quyết các vấn đề liên quan nhưng khác nhau. Iterator tập trung vào tiến trình duyệt và trạng thái cursor. Visitor tập trung vào việc phân phối một thao tác tới đúng kiểu phần tử. Khi ghép chúng, client có thể thay đổi thứ tự hoặc cách duyệt mà vẫn dùng cùng một visitor; ngược lại, có thể thêm phép xử lý mới mà không phải viết lại iterator.

## 1. Hai câu hỏi thiết kế khác nhau

Hãy hình dung một tài liệu gồm nhiều loại phần tử như đoạn văn, hình ảnh và bảng. Ứng dụng có thể cần:

- Duyệt các phần tử theo thứ tự xuất hiện trong tài liệu.
- Tạo văn bản thuần từ các phần tử.
- Tính số lượng hình ảnh.
- Kiểm tra các liên kết hoặc thuộc tính truy cập.
- Xuất tài liệu sang định dạng khác.

Nếu gộp mọi thao tác vào một vòng lặp lớn, client phải kiểm tra kiểu phần tử và chứa nhiều nhánh xử lý. Nếu để từng phần tử tự điều khiển toàn bộ quá trình duyệt, thứ tự duyệt và logic nghiệp vụ lại bị trộn lẫn.

Iterator và Visitor phân chia trách nhiệm:

| Mối quan tâm | Iterator | Visitor |
|---|---|---|
| Câu hỏi chính | Phần tử tiếp theo là gì? | Thực hiện thao tác nào trên phần tử này? |
| Trạng thái điển hình | Cursor, stack, queue, chỉ số hoặc vị trí hiện tại | Kết quả tích lũy, cấu hình thao tác hoặc ngữ cảnh xử lý |
| Hợp đồng tiêu biểu | `hasNext()`, `next()` | `visit(ElementType)` và `accept(visitor)` |
| Điều có thể thay đổi độc lập | Thứ tự và chiến lược duyệt | Phép xử lý áp dụng lên từng kiểu phần tử |

Iterator không cần biết ứng dụng đang render, thống kê hay kiểm tra dữ liệu. Visitor không nhất thiết phải biết phần tử được lấy từ danh sách, cây hay một iterator hợp thành.

## 2. Iterator tách cách lấy phần tử khỏi cấu trúc lưu trữ

Trong Java, `Iterator<E>` cung cấp giao diện duyệt tuần tự:

```java
public interface Iterator<E> {
    boolean hasNext();
    E next();
    // remove() là thao tác tùy chọn.
}
```

Client sử dụng iterator mà không cần biết dữ liệu được lưu trong `ArrayList`, `LinkedList`, cây hoặc một cấu trúc tùy chỉnh. Với `Iterable<E>`, nguồn dữ liệu có thể cung cấp iterator qua `iterator()`.

```java
Iterator<DocumentElement> iterator = document.iterator();
while (iterator.hasNext()) {
    DocumentElement element = iterator.next();
    // Xử lý phần tử hiện tại.
}
```

Iterator chịu trách nhiệm xác định phần tử nào được trả về tiếp theo. Nó có thể thực hiện duyệt tuyến tính, DFS, BFS hoặc một thứ tự nghiệp vụ cụ thể. Khi client chỉ dùng hợp đồng `Iterator`, cách lưu trữ bên trong có thể thay đổi mà vòng lặp không cần thay đổi.

## 3. Visitor tách thao tác khỏi các lớp phần tử

Visitor thường gồm hai phần:

- Các lớp phần tử cung cấp `accept(visitor)` để chuyển quyền xử lý cho visitor phù hợp.
- Visitor khai báo một phương thức `visit(...)` cho từng kiểu phần tử mà nó hỗ trợ.

Ví dụ, một tài liệu có hai loại phần tử:

```java
interface DocumentElement {
    void accept(DocumentVisitor visitor);
}

interface DocumentVisitor {
    void visit(Paragraph paragraph);
    void visit(ImageElement image);
}

final class Paragraph implements DocumentElement {
    private final String text;

    Paragraph(String text) {
        this.text = text;
    }

    String text() {
        return text;
    }

    @Override
    public void accept(DocumentVisitor visitor) {
        visitor.visit(this);
    }
}

final class ImageElement implements DocumentElement {
    private final String source;
    private final String alternativeText;

    ImageElement(String source, String alternativeText) {
        this.source = source;
        this.alternativeText = alternativeText;
    }

    String source() {
        return source;
    }

    String alternativeText() {
        return alternativeText;
    }

    @Override
    public void accept(DocumentVisitor visitor) {
        visitor.visit(this);
    }
}
```

Lời gọi `element.accept(visitor)` kích hoạt dispatch tới phương thức `visit` tương ứng với kiểu phần tử thực tế. Cơ chế này thường được gọi là double dispatch: client gọi `accept` trên phần tử, sau đó phần tử gọi phương thức visitor dành cho kiểu cụ thể của nó.

Visitor có thể chứa logic render, kiểm tra, thống kê hoặc chuyển đổi. Các lớp `Paragraph` và `ImageElement` không cần chứa tất cả những thao tác đó.

## 4. Kết hợp Iterator và Visitor

Một nguồn dữ liệu có thể triển khai `Iterable<DocumentElement>` để cung cấp thứ tự phần tử. Client dùng iterator để lấy từng phần tử rồi gọi `accept(visitor)` để thực hiện thao tác tương ứng.

```java
import java.util.Iterator;
import java.util.List;

final class Document implements Iterable<DocumentElement> {
    private final List<DocumentElement> elements;

    Document(List<DocumentElement> elements) {
        this.elements = List.copyOf(elements);
    }

    @Override
    public Iterator<DocumentElement> iterator() {
        return elements.iterator();
    }
}
```

Một visitor render văn bản có thể được cài đặt như sau:

```java
final class PlainTextVisitor implements DocumentVisitor {
    private final StringBuilder output = new StringBuilder();

    @Override
    public void visit(Paragraph paragraph) {
        output.append(paragraph.text()).append(System.lineSeparator());
    }

    @Override
    public void visit(ImageElement image) {
        output.append("[Hình ảnh: ")
            .append(image.alternativeText())
            .append("]")
            .append(System.lineSeparator());
    }

    String result() {
        return output.toString();
    }
}
```

Client kết hợp hai mẫu:

```java
Document document = new Document(List.of(
    new Paragraph("Iterator điều khiển thứ tự duyệt."),
    new ImageElement("diagram.png", "Sơ đồ kiến trúc"),
    new Paragraph("Visitor thực hiện thao tác trên từng kiểu phần tử.")
));

PlainTextVisitor visitor = new PlainTextVisitor();
Iterator<DocumentElement> iterator = document.iterator();

while (iterator.hasNext()) {
    iterator.next().accept(visitor);
}

System.out.println(visitor.result());
```

Iterator cung cấp các phần tử theo thứ tự tài liệu. Visitor quyết định cách xử lý `Paragraph` và `ImageElement`. Nếu thay đổi cách lưu tài liệu nhưng vẫn cung cấp cùng thứ tự qua `Iterator`, visitor có thể được tái sử dụng. Nếu thêm một thao tác mới, có thể tạo visitor khác mà không phải viết lại vòng duyệt.

## 5. Thay đổi phép xử lý mà không thay đổi iterator

Giả sử ứng dụng cần đếm số lượng phần tử và số hình ảnh. Ta có thể tạo visitor thứ hai:

```java
final class StatisticsVisitor implements DocumentVisitor {
    private int paragraphCount;
    private int imageCount;

    @Override
    public void visit(Paragraph paragraph) {
        paragraphCount++;
    }

    @Override
    public void visit(ImageElement image) {
        imageCount++;
    }

    int paragraphCount() {
        return paragraphCount;
    }

    int imageCount() {
        return imageCount;
    }
}
```

Vòng duyệt không cần biết visitor đang render hay thống kê:

```java
StatisticsVisitor statistics = new StatisticsVisitor();

for (DocumentElement element : document) {
    element.accept(statistics);
}

System.out.println("Đoạn văn: " + statistics.paragraphCount());
System.out.println("Hình ảnh: " + statistics.imageCount());
```

Đây là lợi ích quan trọng của việc tách hai mẫu: vòng lặp giữ nguyên, còn visitor có thể thay đổi theo nhu cầu nghiệp vụ. `for-each` ở đây sử dụng `Iterable` của tài liệu; về mặt ý tưởng, nó tương đương việc lấy iterator rồi gọi `hasNext()` và `next()`.

## 6. Thay đổi chiến lược duyệt mà không thay đổi Visitor

Ở chiều ngược lại, có thể thay đổi nguồn iterator nhưng giữ nguyên visitor. Ví dụ, một cấu trúc tài liệu phân cấp có thể cung cấp iterator preorder, còn một cấu trúc khác cung cấp iterator BFS. Miễn là cả hai trả về `DocumentElement`, visitor vẫn có thể nhận từng phần tử qua `accept()`.

```java
Iterator<DocumentElement> preorder = tree.preorderIterator();
while (preorder.hasNext()) {
    preorder.next().accept(visitor);
}

Iterator<DocumentElement> levelOrder = tree.levelOrderIterator();
while (levelOrder.hasNext()) {
    levelOrder.next().accept(visitor);
}
```

Hai lượt duyệt có thể tạo kết quả khác nhau nếu visitor tích lũy trạng thái theo thứ tự, chẳng hạn nối văn bản hoặc đánh số phần tử. Với visitor chỉ tính tổng hoặc đếm phần tử, thứ tự thường không ảnh hưởng kết quả. Do đó, hợp đồng thứ tự của iterator vẫn quan trọng ngay cả khi logic được chuyển sang Visitor.

Nếu muốn visitor được tái sử dụng cho nhiều lượt, cần xác định cách khởi tạo lại trạng thái. Một visitor tích lũy kết quả như `PlainTextVisitor` thường nên được tạo mới cho mỗi lượt, hoặc cung cấp phương thức reset rõ ràng.

## 7. Visitor có tự duyệt cấu trúc không?

Visitor và Iterator có thể được kết hợp theo nhiều cách. Cần phân biệt hai trách nhiệm:

1. **Duyệt do client/iterator điều khiển:** iterator trả từng phần tử; client gọi `accept(visitor)` trên từng phần tử. Cách này giúp chiến lược duyệt độc lập với thao tác.
2. **Duyệt đệ quy trong `accept()` hoặc visitor:** một nút có thể gọi visitor trên chính nó rồi tiếp tục gọi `accept()` trên các nút con. Cách này tiện cho cây nhỏ, nhưng logic duyệt bị gắn với cấu trúc phần tử hoặc visitor.

Ví dụ một visitor tự đệ quy có thể như sau:

```java
import java.util.List;

interface FileSystemNode {
    void accept(TreeVisitor visitor);
}

interface TreeVisitor {
    void visit(Directory directory);
    void visit(FileNode file);
}

final class Directory implements FileSystemNode {
    private final String name;
    private final List<FileSystemNode> children;

    Directory(String name, List<FileSystemNode> children) {
        this.name = name;
        this.children = List.copyOf(children);
    }

    String name() {
        return name;
    }

    List<FileSystemNode> children() {
        return children;
    }

    @Override
    public void accept(TreeVisitor visitor) {
        visitor.visit(this);
    }
}

final class FileNode implements FileSystemNode {
    private final String name;

    FileNode(String name) {
        this.name = name;
    }

    String name() {
        return name;
    }

    @Override
    public void accept(TreeVisitor visitor) {
        visitor.visit(this);
    }
}

final class TreePrintingVisitor implements TreeVisitor {
    @Override
    public void visit(Directory directory) {
        System.out.println(directory.name());
        for (FileSystemNode child : directory.children()) {
            child.accept(this);
        }
    }

    @Override
    public void visit(FileNode file) {
        System.out.println(file.name());
    }
}
```

Trong thiết kế này, visitor quyết định duyệt con theo thứ tự và đệ quy như thế nào. Nếu sau này cần BFS thay cho DFS, có thể phải thay đổi visitor hoặc cấu trúc `accept()`. Khi muốn thay đổi chiến lược duyệt độc lập, hãy để iterator hoặc một traversal controller quản lý frontier, rồi gửi từng phần tử tới visitor.

Không có một quy tắc bắt buộc rằng Visitor không được đệ quy. Điều quan trọng là chọn rõ nơi sở hữu traversal để tránh có hai nơi cùng duyệt dẫn tới lặp phần tử hoặc bỏ sót phần tử.

## 8. Lợi ích và đánh đổi của việc kết hợp hai mẫu

| Khía cạnh | Lợi ích | Đánh đổi |
|---|---|---|
| Tách trách nhiệm | Iterator quản lý thứ tự; Visitor quản lý thao tác | Có thêm giao diện và lớp phối hợp. |
| Thêm thao tác | Có thể thêm visitor mới mà không sửa iterator | Mỗi visitor cần xử lý các kiểu phần tử được khai báo trong hợp đồng. |
| Thay cấu trúc lưu trữ | Giữ cùng giao diện iterator và phần tử, visitor có thể tái sử dụng | Cần bảo đảm iterator trả về các kiểu phần tử tương thích. |
| Thay chiến lược duyệt | Có thể đổi DFS/BFS hoặc thứ tự mà không đổi logic visitor | Kết quả có thể khác nếu visitor phụ thuộc thứ tự. |
| Kiểm thử | Có thể kiểm thử iterator và visitor độc lập | Cần thêm kiểm thử tích hợp để xác nhận thứ tự và thao tác phối hợp đúng. |

Visitor cổ điển thường thuận lợi khi tập kiểu phần tử tương đối ổn định nhưng ứng dụng cần thêm nhiều thao tác mới. Khi thêm một kiểu phần tử mới, interface visitor và mọi visitor triển khai nó thường phải được cập nhật. Nếu kiểu phần tử thay đổi thường xuyên, chi phí duy trì visitor có thể cao.

## 9. Khi nào chỉ cần Iterator, khi nào cần Visitor?

| Nhu cầu | Lựa chọn phù hợp | Lý do |
|---|---|---|
| Chỉ cần đọc các phần tử theo thứ tự | Iterator | Không cần mô hình hóa nhiều phép xử lý theo kiểu phần tử. |
| Chỉ cần một thao tác đơn giản trên từng phần tử | Iterator kết hợp lambda hoặc `forEach` | Ít lớp và ít cấu trúc hơn Visitor cổ điển. |
| Có nhiều loại phần tử và nhiều thao tác nghiệp vụ | Iterator + Visitor | Tách traversal khỏi các thao tác theo kiểu phần tử. |
| Tập kiểu phần tử ổn định, thao tác mới xuất hiện thường xuyên | Visitor | Dễ thêm operation mới mà không đặt operation vào từng lớp phần tử. |
| Tập kiểu phần tử thay đổi thường xuyên | Cân nhắc đa hình thông thường, pattern khác hoặc visitor linh hoạt | Visitor cổ điển làm mọi visitor phải biết kiểu phần tử mới. |
| Cần thay đổi DFS thành BFS nhưng giữ thao tác | Iterator + Visitor | Thay iterator/traversal, giữ visitor nếu thứ tự không làm thay đổi ý nghĩa thao tác. |

Java cũng cung cấp `Consumer<T>` và các API như `Iterable.forEach(Consumer)` hoặc `Stream.forEach(...)`. Nếu thao tác chỉ cần nhận một giá trị chung mà không cần dispatch theo kiểu cụ thể, lambda thường đơn giản hơn Visitor. Visitor có giá trị khi từng loại phần tử cần hành vi riêng và việc dispatch theo kiểu là một phần rõ ràng của mô hình.

## 10. Kiểm thử Iterator và Visitor độc lập

Việc tách hai mẫu cho phép viết các kiểm thử tập trung:

- Kiểm thử iterator: xác nhận thứ tự, số phần tử, hành vi khi hết phần tử và chính sách thay đổi cấu trúc.
- Kiểm thử visitor: xác nhận từng kiểu phần tử gọi đúng `visit(...)` và tạo ra kết quả mong đợi.
- Kiểm thử tích hợp: xác nhận iterator cung cấp đúng thứ tự phần tử và visitor xử lý từng phần tử đúng một lần.

Ví dụ JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Iterator;
import java.util.List;
import org.junit.jupiter.api.Test;

class IteratorVisitorTest {
    @Test
    void visitorProcessesEachElementInIteratorOrder() {
        Document document = new Document(List.of(
            new Paragraph("Mở đầu"),
            new ImageElement("chart.png", "Biểu đồ"),
            new Paragraph("Kết luận")
        ));

        PlainTextVisitor visitor = new PlainTextVisitor();
        Iterator<DocumentElement> iterator = document.iterator();

        while (iterator.hasNext()) {
            iterator.next().accept(visitor);
        }

        assertEquals(
            "Mở đầu" + System.lineSeparator()
                + "[Hình ảnh: Biểu đồ]" + System.lineSeparator()
                + "Kết luận" + System.lineSeparator(),
            visitor.result()
        );
    }

    @Test
    void statisticsVisitorCountsDifferentElementTypes() {
        Document document = new Document(List.of(
            new Paragraph("A"),
            new ImageElement("a.png", "A"),
            new Paragraph("B")
        ));

        StatisticsVisitor visitor = new StatisticsVisitor();
        for (DocumentElement element : document) {
            element.accept(visitor);
        }

        assertEquals(2, visitor.paragraphCount());
        assertEquals(1, visitor.imageCount());
    }
}
```

Kiểm thử đầu xác nhận iterator và visitor phối hợp theo đúng thứ tự tài liệu. Kiểm thử thứ hai xác nhận visitor dispatch đúng theo kiểu phần tử. Có thể kiểm thử thêm iterator preorder và BFS trên cùng cấu trúc rồi xác nhận visitor nhận các phần tử theo hai thứ tự khác nhau.

## 11. Những lỗi thiết kế thường gặp

- Để visitor tự duyệt cây trong khi client cũng đang dùng iterator để duyệt, khiến một số nút bị xử lý hai lần.
- Đưa logic nghiệp vụ vào iterator, làm iterator phụ thuộc vào mục đích sử dụng cụ thể.
- Dùng một visitor có trạng thái cho nhiều lượt duyệt nhưng không reset trạng thái tích lũy.
- Giả định thứ tự iterator không quan trọng, trong khi visitor đang nối chuỗi, đánh số hoặc tạo báo cáo theo thứ tự.
- Thêm kiểu phần tử mới nhưng quên cập nhật visitor hoặc các bài kiểm thử liên quan.
- Dùng Visitor cổ điển cho một trường hợp chỉ cần một lambda đơn giản, làm tăng số lớp mà không tạo thêm giá trị.

## 12. Checklist khi kết hợp Iterator và Visitor

- Xác định rõ iterator chịu trách nhiệm chọn phần tử và thứ tự duyệt.
- Xác định visitor chịu trách nhiệm xử lý từng kiểu phần tử.
- Công bố thứ tự iterator nếu thứ tự có thể ảnh hưởng kết quả visitor.
- Chọn một nơi duy nhất sở hữu việc đi qua cấu trúc để tránh duyệt lặp.
- Quy định vòng đời và trạng thái của visitor giữa các lượt duyệt.
- Kiểm tra ảnh hưởng khi thêm kiểu phần tử mới vào interface visitor.
- Dùng lambda hoặc `Consumer<T>` nếu chỉ cần một thao tác chung, không cần dispatch theo kiểu.
- Kiểm thử iterator, visitor và luồng tích hợp riêng biệt.

## Ghi nhớ

Iterator trả về các phần tử theo một chiến lược và thứ tự xác định; Visitor nhận từng phần tử để thực hiện một thao tác phù hợp với kiểu cụ thể. Kết hợp hai mẫu giúp thay đổi cách duyệt mà giữ nguyên phép xử lý, hoặc thêm phép xử lý mới mà không viết lại iterator. Hãy quyết định rõ nơi sở hữu traversal, công bố thứ tự khi nó ảnh hưởng kết quả và cân nhắc chi phí cập nhật visitor khi tập kiểu phần tử thay đổi.
