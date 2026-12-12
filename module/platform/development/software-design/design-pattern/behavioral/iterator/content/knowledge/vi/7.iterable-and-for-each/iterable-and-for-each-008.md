# Iterable.forEach() và lựa chọn giữa callback với điều khiển con trỏ

Trong Java, **Iterable<T>.forEach()** cho phép xử lý từng phần tử của một nguồn dữ liệu bằng một callback kiểu **Consumer<? super T>**. Cách viết này ngắn gọn khi Client muốn thực hiện cùng một hành động cho mọi phần tử. Tuy nhiên, callback chỉ nhận giá trị phần tử; nó không cung cấp trực tiếp quyền điều khiển con trỏ Iterator. Khi cần dừng sớm, bỏ qua một phần tử theo luồng điều khiển của vòng lặp, xóa phần tử qua Iterator hoặc phối hợp nhiều thao tác duyệt, Client nên chọn vòng lặp for-each hoặc Iterator tường minh.

Việc chọn cách duyệt cần bắt đầu từ nhu cầu của Client: xử lý tất cả phần tử, hay kiểm soát chính xác quá trình duyệt? Cả ba cách đều dựa trên giao thức Iterable/Iterator, nhưng thể hiện mức điều khiển khác nhau.

## Iterable.forEach() hoạt động như thế nào?

Từ Java 8, giao diện **Iterable<T>** có phương thức mặc định:

~~~java
default void forEach(Consumer<? super T> action)
~~~

Consumer là một functional interface có phương thức **accept(T value)** và không trả về kết quả. Client truyền vào một lambda hoặc method reference để mô tả hành động cần thực hiện cho từng phần tử:

~~~java
List<String> names = Arrays.asList("An", "Binh", "Chi");

names.forEach(name -> System.out.println(name));
names.forEach(System.out::println);
~~~

Hai cách viết trên có cùng ý nghĩa. Lambda hữu ích khi cần một khối xử lý gồm nhiều câu lệnh; method reference phù hợp khi chỉ cần gọi một phương thức đã có.

Triển khai mặc định của Iterable có thể được hiểu tương đương với:

~~~java
default void forEach(Consumer<? super T> action) {
    Objects.requireNonNull(action);
    for (T element : this) {
        action.accept(element);
    }
}
~~~

Vòng lặp for-each trong phần triển khai mặc định lấy Iterator từ Iterable và gọi callback cho từng phần tử. Nhờ vậy, Client chỉ cần biết nguồn dữ liệu có thể duyệt và hành động muốn áp dụng; nó không cần tự quản lý cursor.

Một lớp triển khai Iterable có thể ghi đè phương thức mặc định này. Vì vậy, khi cần biết chính xác hành vi của một collection cụ thể, hãy xem hợp đồng mà lớp đó công bố. Theo hợp đồng chung, trừ khi lớp triển khai quy định khác, hành động được thực hiện theo thứ tự duyệt của Iterable nếu thứ tự đó được xác định.

## Callback Consumer và cách truyền hành động

Kiểu tham số **Consumer<? super T>** cho phép callback nhận T hoặc một kiểu cha của T. Điều này giúp tái sử dụng hành động đã viết cho kiểu tổng quát hơn. Ví dụ:

~~~java
static void printAll(Iterable<String> source) {
    source.forEach(System.out::println);
}

static void reportAll(Iterable<String> source) {
    source.forEach(value -> {
        System.out.println("Processing: " + value);
        saveAuditRecord(value);
    });
}
~~~

Ở đây, **printAll** chỉ truyền một method reference. **reportAll** truyền một lambda có nhiều câu lệnh. Cả hai phương thức không phải tự gọi **iterator()**, **hasNext()** hay **next()**.

Callback không nhận chỉ số phần tử hoặc đối tượng Iterator. Nếu cần vị trí, Client phải tự duy trì bộ đếm bên ngoài, hoặc chọn một API khác cung cấp thông tin đó. Không nên giả định rằng Consumer biết vị trí hiện tại trong collection.

## forEach không cung cấp break và continue

Với vòng lặp thông thường, Client có thể dùng **break** để kết thúc lượt duyệt và **continue** để chuyển sang phần tử kế tiếp:

~~~java
for (String name : names) {
    if (name.isBlank()) {
        continue;
    }
    if (name.equals("Binh")) {
        break;
    }
    process(name);
}
~~~

Trong lambda truyền cho **forEach()**, các lệnh break và continue không thể điều khiển vòng lặp bên trong phương thức forEach. Một lệnh **return** trong lambda chỉ kết thúc lần gọi callback hiện tại; phương thức forEach vẫn tiếp tục với phần tử kế tiếp:

~~~java
names.forEach(name -> {
    if (name.isBlank()) {
        return; // Chỉ bỏ qua phần còn lại của callback cho tên này.
    }
    process(name);
});
~~~

Đoạn mã trên bỏ qua phần xử lý còn lại của phần tử rỗng, nhưng không dừng toàn bộ lượt duyệt. Nếu Client cần dừng khi gặp điều kiện, hãy dùng vòng lặp for-each hoặc Iterator tường minh:

~~~java
for (String name : names) {
    if (name.equals("Binh")) {
        break;
    }
    process(name);
}
~~~

Có thể ném một ngoại lệ để thoát khỏi callback, nhưng dùng ngoại lệ làm cơ chế điều khiển luồng thông thường khiến mã khó đọc và khó bảo trì. Hãy chọn vòng lặp có break khi việc dừng sớm là một phần tự nhiên của thuật toán.

## Khi cần điều khiển Iterator trực tiếp

Nếu Client cần biết và điều khiển trạng thái lượt duyệt, hãy lấy Iterator:

~~~java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (shouldProcess(name)) {
        process(name);
    }
}
~~~

Iterator tường minh phù hợp khi Client cần:

- Dừng ngay khi tìm thấy phần tử thỏa điều kiện.
- Xóa phần tử vừa trả về thông qua **iterator.remove()**, nếu Iterator hỗ trợ xóa.
- Tiêu thụ phần còn lại của một lượt duyệt đã bắt đầu ở vị trí hiện tại.
- Kết hợp nhiều thao tác phụ thuộc vào vị trí cursor hiện tại.

Ví dụ xóa phần tử rỗng trong lúc duyệt:

~~~java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.isBlank()) {
        iterator.remove();
    }
}
~~~

Phương thức **remove()** là thao tác tùy chọn. Nếu Iterator không hỗ trợ xóa, lời gọi sẽ ném **UnsupportedOperationException**. Với Iterator có hỗ trợ, remove chỉ được gọi sau một lần next thành công và chỉ một lần cho phần tử vừa trả về; gọi sai trạng thái sẽ ném **IllegalStateException**. Đây là lý do cần Iterator tường minh khi thao tác xóa gắn với trạng thái duyệt.

Nếu chỉ muốn xóa các phần tử thỏa một điều kiện từ Collection, **removeIf(Predicate)** thường diễn đạt ý định rõ hơn. Tuy nhiên, hành vi sửa đổi vẫn phụ thuộc vào hợp đồng của collection và predicate không nên tự ý thay đổi cấu trúc đang được duyệt.

## Phân biệt Iterable.forEach() và Iterator.forEachRemaining()

Hai phương thức có tên gần giống nhau nhưng nhận đối tượng và trạng thái duyệt khác nhau:

| Phương thức | Được gọi trên | Bắt đầu từ đâu? | Khi nào phù hợp? |
| --- | --- | --- | --- |
| **Iterable.forEach(action)** | Nguồn Iterable | Triển khai mặc định yêu cầu Iterator từ nguồn rồi duyệt theo lượt đó. | Xử lý tất cả phần tử của nguồn bằng callback. |
| **Iterator.forEachRemaining(action)** | Một Iterator cụ thể | Tiếp tục từ cursor hiện tại đến khi hết phần tử. | Đã duyệt một phần bằng Iterator và muốn xử lý phần còn lại bằng callback. |

Ví dụ, sau khi lấy phần tử đầu tiên bằng Iterator, **forEachRemaining()** chỉ xử lý các phần tử còn lại:

~~~java
Iterator<String> iterator = names.iterator();

if (iterator.hasNext()) {
    System.out.println("First: " + iterator.next());
}

iterator.forEachRemaining(System.out::println);
~~~

Trong ví dụ này, phần tử đầu tiên được xử lý riêng; callback chỉ nhận các phần tử còn lại. Nếu gọi **names.forEach(...)** thay vào đó, phương thức Iterable sẽ thực hiện một lượt duyệt của nguồn theo triển khai của nó, không tiếp tục cursor của Iterator đang có.

## Ngoại lệ và thay đổi collection trong callback

Nếu callback ném một ngoại lệ, ngoại lệ đó được truyền về Client và quá trình xử lý dừng tại lần gọi gây lỗi. Các phần tử sau đó không được xử lý trong lượt gọi này. Kiểu Consumer không khai báo checked exception, vì vậy một callback không thể trực tiếp ném checked exception mà không bắt hoặc chuyển đổi nó.

Ví dụ bắt lỗi ngay trong callback:

~~~java
source.forEach(value -> {
    try {
        writeToFile(value);
    } catch (IOException exception) {
        throw new UncheckedIOException(exception);
    }
});
~~~

Khi **action** là null, Iterable.forEach() phải báo **NullPointerException**. Khi hành động có thể thất bại, hãy quyết định rõ liệu lỗi cần dừng toàn bộ lượt duyệt hay được ghi nhận để tiếp tục xử lý các phần tử khác.

Không nên tùy tiện thêm hoặc xóa phần tử cấu trúc của collection ngay bên trong callback. Với collection fail-fast, sửa đổi cấu trúc ngoài Iterator có thể dẫn đến **ConcurrentModificationException**. Collection đồng thời có thể định nghĩa chính sách duyệt khác, chẳng hạn weakly consistent; hãy dựa vào tài liệu của lớp cụ thể thay vì giả định mọi collection phản ứng giống nhau.

Nếu cần xóa phần tử khi duyệt, dùng Iterator.remove() khi được hỗ trợ hoặc dùng removeIf() cho điều kiện xóa. Nếu cần thêm hoặc thay đổi cấu trúc, cách an toàn thường là ghi nhận các thay đổi rồi áp dụng sau khi lượt duyệt hoàn tất, trừ khi collection công bố một cơ chế khác.

## Chọn cách duyệt theo yêu cầu

| Nhu cầu của Client | Cách nên chọn | Lý do |
| --- | --- | --- |
| Gọi cùng một hành động cho mọi phần tử | **Iterable.forEach()** | Callback ngắn gọn, không cần quản lý cursor. |
| Chỉ in, ghi log hoặc gửi từng phần tử đến một hàm | **Iterable.forEach()** với method reference | Thể hiện trực tiếp hành động áp dụng cho mỗi giá trị. |
| Bỏ qua phần tử hoặc dừng sớm bằng break/continue | **Vòng lặp for-each** | Có điều khiển luồng quen thuộc của Java. |
| Xóa phần tử vừa duyệt | **Iterator** tường minh | Có thể gọi remove() theo hợp đồng và trạng thái Iterator. |
| Tiếp tục xử lý từ cursor hiện tại | **Iterator.forEachRemaining()** | Không tạo một lượt duyệt mới; dùng phần còn lại của Iterator hiện có. |
| Xóa theo một điều kiện đơn giản trên Collection | **Collection.removeIf()** | Ý định lọc và xóa được thể hiện rõ qua Predicate. |

Không có cách viết nào tốt nhất cho mọi trường hợp. Hãy dùng callback khi thuật toán thực sự là “làm việc này với từng phần tử”. Hãy dùng vòng lặp khi thứ tự điều khiển, điểm dừng hoặc trạng thái Iterator là một phần của thuật toán.

## Ví dụ tổng hợp

Giả sử Client nhận danh sách công việc dưới dạng **Iterable<String>**. Client có thể dùng ba cách theo ba mục tiêu khác nhau:

~~~java
static void printTasks(Iterable<String> tasks) {
    // Mục tiêu: xử lý mọi phần tử.
    tasks.forEach(System.out::println);
}

static boolean containsTask(
        Iterable<String> tasks, String expected) {
    // Mục tiêu: dừng ngay khi tìm thấy.
    for (String task : tasks) {
        if (task.equals(expected)) {
            return true;
        }
    }
    return false;
}

static void removeCompletedTasks(List<String> tasks) {
    // Mục tiêu: xóa phần tử theo điều kiện.
    Iterator<String> iterator = tasks.iterator();
    while (iterator.hasNext()) {
        String task = iterator.next();
        if (task.startsWith("DONE:")) {
            iterator.remove();
        }
    }
}
~~~

Ba phương thức cùng làm việc với các phần tử tuần tự, nhưng yêu cầu khác nhau: in mọi phần tử phù hợp với callback; tìm kiếm cần điểm dừng; xóa cần quyền thao tác trên Iterator. Chọn đúng cơ chế giúp Client thể hiện ý định rõ ràng và tôn trọng hợp đồng của collection.

## Kiểm tra hành vi và trường hợp biên

Khi viết Client dùng Iterable.forEach() hoặc Iterator, hãy kiểm tra:

| Trường hợp | Điều cần xác minh |
| --- | --- |
| Iterable rỗng | Callback không được gọi lần nào; lượt duyệt kết thúc bình thường. |
| Iterable có một phần tử | Callback được gọi đúng một lần. |
| Iterable có thứ tự xác định | Callback được gọi theo đúng thứ tự duyệt được công bố. |
| Callback gọi return | Chỉ lần gọi callback hiện tại kết thúc; phần tử sau vẫn được xử lý. |
| Callback ném ngoại lệ | Ngoại lệ truyền về Client và lượt xử lý dừng tại đó. |
| Callback null | Iterable.forEach() báo NullPointerException. |
| Iterator đã đọc một phần | forEachRemaining() chỉ xử lý phần tử còn lại. |
| Iterator hết phần tử | next() ném NoSuchElementException; hasNext() trả về false. |
| Xóa qua Iterator | Chỉ xóa sau next() thành công và không xóa hai lần liên tiếp. |
| Sửa cấu trúc trong callback | Hành vi tuân theo hợp đồng của collection; không giả định luôn an toàn. |

Một điểm kiểm tra quan trọng là đừng nhầm **return** trong lambda với **break** của vòng lặp. Nếu yêu cầu nghiệp vụ nói “dừng khi gặp phần tử đầu tiên thỏa điều kiện”, hãy dùng vòng lặp có điểm dừng rõ ràng hoặc một thao tác tìm kiếm phù hợp, thay vì cố biến callback thành một vòng lặp có điều khiển.

## Checklist lựa chọn

- Chỉ cần thực hiện một hành động cho từng phần tử: dùng **Iterable.forEach()**.
- Cần viết nhiều câu lệnh cho mỗi phần tử: truyền lambda dạng khối.
- Cần method reference ngắn gọn: dùng **System.out::println** hoặc phương thức phù hợp.
- Cần break hoặc continue: dùng vòng lặp for-each.
- Cần gọi remove() hoặc điều khiển cursor: dùng Iterator tường minh.
- Đã có Iterator ở giữa lượt duyệt và muốn xử lý phần còn lại: dùng **forEachRemaining()**.
- Cần xóa theo điều kiện trên Collection: cân nhắc **removeIf()**.
- Cần xử lý sửa đổi collection trong khi duyệt: đọc hợp đồng của collection cụ thể và kiểm thử chính sách đó.

Iterable.forEach() làm cho thao tác trên từng phần tử ngắn gọn và dễ đọc. Iterator vẫn là giao thức nền tảng khi Client cần kiểm soát tiến trình duyệt. Hiểu rõ giới hạn của callback giúp chọn đúng công cụ mà không làm mất khả năng kiểm soát trạng thái của lượt duyệt.
