# Chọn Iterator khi cần dừng sớm, giữ con trỏ hoặc xóa có kiểm soát

Trong Java Collections Framework, Client có nhiều cách duyệt một tập hợp: vòng lặp for-each, phương thức **Iterable.forEach()**, **Iterator** tường minh hoặc **Iterator.forEachRemaining()**. Khi chỉ cần áp dụng một hành động cho mọi phần tử, callback hoặc for-each thường đủ. Khi thuật toán cần dừng ngay tại một phần tử, tiếp tục từ đúng vị trí đang duyệt hoặc xóa phần tử hiện tại theo hợp đồng của collection, Iterator tường minh là lựa chọn phù hợp.

Iterator tách trạng thái của một lượt duyệt khỏi cấu trúc lưu trữ. Client giữ đối tượng Iterator và điều khiển việc kiểm tra, lấy phần tử, xóa phần tử trong phạm vi được hỗ trợ. Cách làm này áp dụng cho nhiều loại collection như List, Set và các view của Map, dù thứ tự duyệt và chính sách sửa đổi phụ thuộc vào từng collection cụ thể.

## Giao thức cơ bản của Iterator

Giao diện **Iterator<E>** cung cấp ba thao tác thường dùng:

- **hasNext()** cho biết còn phần tử tiếp theo hay không. Thao tác này không tiêu thụ phần tử và không tiến cursor.
- **next()** trả về phần tử tiếp theo và tiến trạng thái duyệt. Nếu không còn phần tử, lời gọi phải ném **NoSuchElementException**.
- **remove()** là thao tác tùy chọn, xóa phần tử cuối cùng được trả về bởi lần gọi next gần nhất. Nó chỉ được gọi một lần sau mỗi lần next thành công. Nếu Iterator không hỗ trợ xóa, lời gọi ném **UnsupportedOperationException**; nếu trạng thái hiện tại không cho phép xóa, lời gọi ném **IllegalStateException**.

Một lượt duyệt tường minh thường có dạng:

~~~java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    process(name);
}
~~~

Mỗi lần gọi **iterator()** trên một Iterable thường tạo một lượt duyệt mới với trạng thái riêng. Hai Iterator từ cùng một collection có thể ở hai vị trí khác nhau. Khi truyền một Iterator cho phương thức khác, Client cũng truyền cả trạng thái hiện tại của lượt duyệt đó.

## Dừng sớm khi tìm thấy kết quả

Vòng lặp for-each cho phép dùng break và return để dừng sớm. Iterator tường minh cũng hỗ trợ điều đó, đồng thời cho phép Client kiểm soát chính xác cursor:

~~~java
static boolean containsCode(
        Iterable<String> codes, String expected) {
    Iterator<String> iterator = codes.iterator();

    while (iterator.hasNext()) {
        String code = iterator.next();
        if (code.equals(expected)) {
            return true;
        }
    }

    return false;
}
~~~

Phương thức trên không duyệt phần còn lại sau khi tìm thấy kết quả. Điều này hữu ích khi nguồn dữ liệu lớn, việc xử lý mỗi phần tử tốn kém hoặc collection được duyệt theo một thứ tự có ý nghĩa. Nếu chỉ cần kiểm tra điều kiện trên một Iterable, vòng lặp for-each có thể biểu đạt cùng thuật toán ngắn gọn hơn; Iterator trở nên cần thiết khi Client còn phải giữ hoặc truyền tiếp trạng thái cursor.

Không nên gọi **next()** khi chưa kiểm tra **hasNext()** nếu thuật toán cần xử lý hết dữ liệu có thể có. Nếu dữ liệu đã hết, next ném NoSuchElementException. Ngoại lệ này là tín hiệu kết thúc theo hợp đồng, không nên dùng như cơ chế điều khiển vòng lặp thông thường.

## Giữ cursor và tiếp tục lượt duyệt

Iterator là một đối tượng có trạng thái. Sau mỗi lần next thành công, cursor chuyển sang phần tử tiếp theo. Vì vậy Client có thể đọc một phần tử, xử lý riêng, rồi tiếp tục duyệt phần còn lại:

~~~java
Iterator<String> iterator = names.iterator();

if (iterator.hasNext()) {
    String first = iterator.next();
    handleHeader(first);
}

while (iterator.hasNext()) {
    handleDetail(iterator.next());
}
~~~

Nếu một phương thức nhận Iterator, nó tiếp tục từ vị trí hiện tại thay vì tự tạo một lượt duyệt mới:

~~~java
static void processRemaining(Iterator<String> iterator) {
    while (iterator.hasNext()) {
        process(iterator.next());
    }
}
~~~

Điều này đặc biệt hữu ích khi nhiều thành phần phối hợp trên cùng một luồng phần tử. Tuy nhiên, truyền Iterator cũng có nghĩa là bên nhận có thể tiêu thụ trạng thái mà bên gọi định sử dụng tiếp. Hãy xác định rõ quyền sở hữu lượt duyệt: bên nào được phép gọi next, remove hoặc tiêu thụ phần còn lại.

Nếu Client chỉ muốn áp dụng một hành động cho tất cả phần tử còn lại, có thể dùng **Iterator.forEachRemaining(Consumer)**:

~~~java
Iterator<String> iterator = names.iterator();
if (iterator.hasNext()) {
    handleHeader(iterator.next());
}
iterator.forEachRemaining(this::handleDetail);
~~~

Phương thức này bắt đầu từ cursor hiện tại và tiêu thụ các phần tử còn lại. Callback không nhận Iterator, nên không thể dùng break hoặc gọi remove trực tiếp trên Iterator đó từ callback. Khi cần điều khiển từng bước, hãy giữ vòng lặp while.

## Xóa có kiểm soát trong lúc duyệt

Một lý do quan trọng để dùng Iterator tường minh là xóa phần tử hiện tại mà không sửa collection trực tiếp. Ví dụ, xóa các tên rỗng khỏi một List:

~~~java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "", "Binh", "", "Chi"));

Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.isBlank()) {
        iterator.remove();
    }
}

System.out.println(names); // [An, Binh, Chi]
~~~

Khi gọi **iterator.remove()**, Iterator chịu trách nhiệm cập nhật cấu trúc collection và trạng thái duyệt. Với ArrayList, các phần tử phía sau được dịch chuyển và cursor được điều chỉnh để lần next tiếp theo không bỏ qua phần tử. Client không cần biết chi tiết này.

Không xóa trực tiếp qua collection trong khi đang dùng một Iterator fail-fast:

~~~java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.isBlank()) {
        names.remove(name); // Có thể gây ConcurrentModificationException
    }
}
~~~

Việc sửa cấu trúc bên ngoài Iterator có thể khiến Iterator phát hiện sửa đổi và ném **ConcurrentModificationException** ở một thao tác duyệt tiếp theo. Với ArrayList, hành vi này thường được gọi là fail-fast. Hãy dùng iterator.remove() nếu Iterator hỗ trợ, hoặc dùng **Collection.removeIf(Predicate)** khi ý định chỉ là xóa mọi phần tử thỏa một điều kiện:

~~~java
names.removeIf(String::isBlank);
~~~

removeIf phù hợp cho thao tác lọc ngắn gọn trên Collection. Iterator tường minh phù hợp khi việc xóa xen kẽ với xử lý khác, khi cần dừng sớm hoặc khi Client phải giữ cursor để tiếp tục một thuật toán phức tạp hơn.

## Iterator và các cách duyệt khác

| Cách duyệt | Điều khiển dừng sớm | Truy cập cursor | Xóa phần tử đang duyệt |
| --- | --- | --- | --- |
| Vòng lặp for-each | Có break, continue, return | Không giữ Iterator trực tiếp | Không thể gọi iterator.remove() trực tiếp |
| Iterable.forEach(action) | Không có break/continue; return chỉ kết thúc callback hiện tại | Không | Không có Iterator trong callback |
| Iterator tường minh | Có thể kết thúc vòng lặp tại bất kỳ bước nào | Có, qua trạng thái Iterator | Có nếu Iterator hỗ trợ remove |
| Iterator.forEachRemaining(action) | Callback không điều khiển được vòng lặp bên trong | Iterator được tiêu thụ từ vị trí hiện tại | Không trực tiếp qua callback |
| Collection.removeIf(predicate) | Không phải API tìm kiếm/dừng sớm | Không | Collection thực hiện xóa theo Predicate |

Chọn cách duyệt theo thao tác thực tế. For-each dễ đọc cho vòng lặp thông thường. forEach phù hợp với hành động áp dụng đồng đều. Iterator tường minh dành cho thuật toán cần trạng thái và quyền điều khiển. removeIf dành cho lọc và xóa theo một điều kiện.

## Dùng Iterator với các loại Collection

Java Collections Framework cung cấp nhiều kiểu collection, nhưng không phải tất cả đều có cùng thứ tự hoặc cùng chính sách sửa đổi:

| Collection | Đặc điểm cần nhớ khi duyệt |
| --- | --- |
| **ArrayList** | Duyệt theo thứ tự chỉ số. Iterator hỗ trợ remove; sửa đổi cấu trúc bên ngoài Iterator có thể bị phát hiện bằng fail-fast. |
| **LinkedList** | Duyệt theo thứ tự liên kết. Iterator hỗ trợ remove; ListIterator còn cho phép duyệt hai chiều và cập nhật theo hợp đồng của ListIterator. |
| **HashSet** | Iterator duyệt các phần tử theo thứ tự không được bảo đảm. Không nên dựa vào thứ tự quan sát giữa các lần duyệt. |
| **TreeSet** | Iterator duyệt theo thứ tự sắp xếp của Set. Thứ tự đến từ comparator hoặc thứ tự tự nhiên của phần tử. |
| **Map.entrySet()** | Iterator duyệt các Entry của Map. Xóa Entry qua Iterator có thể xóa mapping tương ứng nếu Iterator hỗ trợ thao tác đó. |

Ví dụ duyệt Map và xóa các mapping có giá trị không hợp lệ:

~~~java
Map<String, Integer> scores = new HashMap<>();
scores.put("An", 8);
scores.put("Binh", -1);
scores.put("Chi", 9);

Iterator<Map.Entry<String, Integer>> iterator =
    scores.entrySet().iterator();

while (iterator.hasNext()) {
    Map.Entry<String, Integer> entry = iterator.next();
    if (entry.getValue() < 0) {
        iterator.remove();
    }
}
~~~

Map không trực tiếp triển khai Iterable. Client lấy một view như **keySet()**, **values()** hoặc **entrySet()**, rồi yêu cầu Iterator từ view đó. Các view phản ánh mapping trong Map và hỗ trợ những thao tác được Map công bố.

## ListIterator khi cần đi hai chiều

Nếu Client cần đi tới rồi quay lại trong một List, **ListIterator<E>** cung cấp giao thức mở rộng:

- **hasNext()** và **next()** để đi tới.
- **hasPrevious()** và **previous()** để đi lùi.
- **nextIndex()** và **previousIndex()** để xem vị trí tương đối.
- **remove()**, **set(E)** và **add(E)** để cập nhật List theo hợp đồng của ListIterator.

Ví dụ:

~~~java
List<String> steps = new ArrayList<>(
    Arrays.asList("Plan", "Build", "Review"));

ListIterator<String> cursor = steps.listIterator();
while (cursor.hasNext()) {
    String step = cursor.next();
    if (step.equals("Build")) {
        cursor.set("Implement");
        cursor.add("Test");
    }
}
~~~

ListIterator phù hợp khi thuật toán cần đi lùi, thay thế phần tử vừa đọc hoặc chèn tại vị trí cursor. Nếu chỉ duyệt một chiều, Iterator là giao thức nhỏ và rõ ràng hơn. Không thể yêu cầu ListIterator từ mọi Iterable; đây là khả năng riêng của List.

## Sửa đổi collection và duyệt đồng thời

Nhiều collection thông thường như ArrayList và HashSet sử dụng Iterator fail-fast. Nếu cấu trúc bị thay đổi ngoài các thao tác được Iterator cho phép, Iterator có thể ném **ConcurrentModificationException**. Đây là cơ chế phát hiện lỗi sử dụng, không phải bảo đảm đồng bộ luồng. Việc phát hiện chỉ mang tính best-effort; chương trình không được dựa vào ngoại lệ này để đồng bộ hoặc điều phối truy cập giữa các luồng.

Một số collection đồng thời định nghĩa hành vi duyệt khác:

- **CopyOnWriteArrayList** cung cấp Iterator dựa trên snapshot tại thời điểm tạo. Iterator không nhìn thấy các thay đổi cấu trúc được thực hiện sau đó và không hỗ trợ remove.
- **ConcurrentHashMap** cung cấp Iterator weakly consistent. Iterator không ném ConcurrentModificationException chỉ vì Map bị cập nhật đồng thời; nó có thể phản ánh một số thay đổi diễn ra trong hoặc sau khi tạo Iterator, nhưng không phải một snapshot nhất quán tại một thời điểm duy nhất.

Vì vậy, khi cần dừng sớm hoặc xóa phần tử, hãy kiểm tra hợp đồng của collection cụ thể. Không phải Iterator nào cũng hỗ trợ remove; không phải lượt duyệt nào cũng là snapshot; và fail-fast không làm collection trở nên thread-safe.

## Các lỗi thường gặp và cách xử lý

| Lỗi | Vì sao xảy ra | Cách xử lý |
| --- | --- | --- |
| Gọi next() sau khi đã hết | Không kiểm tra phần tử còn lại. | Kiểm tra hasNext() hoặc xử lý NoSuchElementException theo hợp đồng. |
| Gọi remove() trước next() | Chưa có phần tử hợp lệ vừa được trả về. | Chỉ gọi remove() sau next() thành công. |
| Gọi remove() hai lần liên tiếp | Phần tử vừa trả về đã bị xóa. | Gọi next() thành công trước khi xóa phần tử tiếp theo. |
| Xóa qua collection trong vòng lặp Iterator | Thay đổi cấu trúc ngoài Iterator có thể làm lượt duyệt fail-fast. | Dùng iterator.remove() nếu được hỗ trợ hoặc removeIf(). |
| Giả định HashSet có thứ tự cố định | HashSet không cam kết thứ tự duyệt. | Dùng List hoặc TreeSet nếu thuật toán cần thứ tự xác định. |
| Dùng Iterator như snapshot | Iterator của collection thông thường có thể quan sát hoặc phát hiện thay đổi theo chính sách riêng. | Chọn collection snapshot hoặc sao chép dữ liệu nếu cần snapshot. |
| Cho rằng fail-fast bảo đảm an toàn đa luồng | Fail-fast chỉ là phát hiện best-effort. | Dùng cấu trúc đồng thời hoặc đồng bộ phù hợp. |

## Ví dụ chọn cơ chế theo yêu cầu

Giả sử một ứng dụng duyệt danh sách công việc:

~~~java
static void printAll(Iterable<String> tasks) {
    // Chỉ xử lý mọi phần tử: forEach hoặc for-each đều phù hợp.
    tasks.forEach(System.out::println);
}

static boolean hasUrgentTask(Iterable<String> tasks) {
    // Dừng ngay khi tìm thấy công việc khẩn cấp.
    Iterator<String> iterator = tasks.iterator();
    while (iterator.hasNext()) {
        if (iterator.next().startsWith("URGENT:")) {
            return true;
        }
    }
    return false;
}

static int removeArchived(Collection<String> tasks) {
    // Xóa có kiểm soát và đếm số phần tử đã xóa.
    int removed = 0;
    Iterator<String> iterator = tasks.iterator();
    while (iterator.hasNext()) {
        if (iterator.next().startsWith("ARCHIVED:")) {
            iterator.remove();
            removed++;
        }
    }
    return removed;
}
~~~

Trong phương thức đầu, callback thể hiện hành động cho từng phần tử. Phương thức thứ hai cần dừng ngay khi có kết quả, nên giữ Iterator và trả về sớm. Phương thức thứ ba cần xóa và đếm số phần tử, nên dùng Iterator tường minh để thao tác xóa gắn với phần tử vừa lấy.

## Checklist trước khi chọn Iterator

- Thuật toán có cần dừng ngay khi tìm thấy một phần tử không?
- Client có cần tiếp tục từ cursor hiện tại hoặc truyền lượt duyệt cho thành phần khác không?
- Có cần xóa phần tử vừa trả về trong lúc duyệt không, và Iterator cụ thể có hỗ trợ remove không?
- Collection có thứ tự duyệt được bảo đảm hay không?
- Collection sử dụng fail-fast, snapshot hay weakly consistent khi có sửa đổi?
- Có thể dùng for-each, forEach hoặc removeIf đơn giản hơn cho thao tác thực tế không?

Iterator tường minh phù hợp khi trạng thái duyệt là một phần của thuật toán: Client cần dừng sớm, giữ cursor hoặc xóa có kiểm soát. Chọn giao thức dựa trên hợp đồng của collection giúp mã sử dụng rõ ràng và tránh giả định sai về thứ tự, khả năng sửa đổi hay truy cập đồng thời.
