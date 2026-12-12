# Iterator và Stream: điều khiển con trỏ so với chuỗi phép xử lý

Iterator và Stream đều giúp chương trình làm việc với các phần tử theo một trình tự, nhưng chúng đặt quyền điều khiển ở hai nơi khác nhau. Với Iterator, mã gọi chủ động hỏi phần tử kế tiếp và quyết định khi nào dừng. Với Stream, mã mô tả chuỗi phép xử lý cần áp dụng; thư viện điều phối việc lấy phần tử từ nguồn và chuyển chúng qua các phép xử lý đó.

Phân biệt hai cách tiếp cận này giúp chọn đúng API: dùng Iterator khi cần kiểm soát từng bước duyệt hoặc cập nhật phần tử trong lúc duyệt; dùng Stream khi muốn diễn đạt rõ ràng việc lọc, biến đổi, tổng hợp hay tìm kiếm dữ liệu.

## Mục tiêu

Sau bài học, người học có thể:

- Giải thích được sự khác nhau giữa duyệt bên ngoài bằng Iterator và duyệt bên trong bằng Stream.
- Mô tả vòng đời của một Stream pipeline, gồm nguồn dữ liệu, các phép xử lý trung gian và phép xử lý kết thúc.
- Chọn Iterator, ListIterator hoặc Stream theo yêu cầu điều khiển, biến đổi và tổng hợp dữ liệu.
- Nhận diện rủi ro khi thay đổi collection trong lúc duyệt, khi dùng Stream song song hoặc khi tái sử dụng một Stream.
- Kết nối hai API khi cần chuyển từ Iterable sang Stream hoặc từ Stream sang Iterator.

## 1. Hai mô hình điều khiển việc duyệt

### Iterator: mã gọi điều khiển con trỏ

Iterator là một đối tượng đại diện cho vị trí hiện tại trong một lượt duyệt. Mã gọi yêu cầu phần tử tiếp theo bằng next(), kiểm tra còn phần tử hay không bằng hasNext(), rồi tự quyết định làm gì và có tiếp tục hay dừng.

Đây là kiểu duyệt bên ngoài (external iteration): vòng lặp nằm trong mã ứng dụng và mã ứng dụng điều khiển nhịp duyệt.

~~~java
List<String> names = Arrays.asList("An", "Bình", "Chi");
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    System.out.println(name);
}
~~~

Iterator không cần tiết lộ collection lưu phần tử bằng mảng, danh sách liên kết hay cấu trúc khác. Người gọi chỉ làm việc với hợp đồng duyệt. Trạng thái con trỏ thuộc về iterator, vì vậy hai iterator lấy từ cùng một collection có thể duyệt độc lập.

Iterator cơ bản chỉ đi theo chiều tiến. Với ListIterator, người gọi còn có thể đi lùi, xem chỉ số tương đối và thực hiện một số cập nhật tại vị trí duyệt. Các thao tác cập nhật này chỉ có trên ListIterator và phụ thuộc hợp đồng của danh sách.

### Stream: mã gọi mô tả chuỗi phép xử lý

Stream là một luồng phần tử được đưa qua một pipeline. Người gọi khai báo các phép xử lý trung gian như filter(), map() hoặc sorted(), sau đó kết thúc pipeline bằng một thao tác như collect(), count(), reduce() hoặc findFirst().

Đây là kiểu duyệt bên trong (internal iteration): thư viện điều phối việc lấy phần tử và gọi các phép xử lý. Mã ứng dụng tập trung mô tả kết quả mong muốn.

~~~java
List<String> names = Arrays.asList("An", "Bình", "Chi");

List<String> result = names.stream()
        .filter(name -> name.length() >= 3)
        .map(String::toUpperCase)
        .collect(Collectors.toList());

System.out.println(result);
~~~

Pipeline trên diễn đạt hai việc: chỉ giữ tên có độ dài ít nhất ba ký tự, sau đó chuyển chúng thành chữ hoa. Mã không tự gọi next() cho từng phần tử. Stream điều phối quá trình duyệt khi có thao tác kết thúc.

Stream không phải một collection mới và thường không lưu sẵn toàn bộ kết quả của các phép trung gian. Nó mô tả cách lấy phần tử từ nguồn và xử lý chúng. Muốn giữ kết quả để dùng lại, hãy thu thập chúng vào một collection hoặc cấu trúc phù hợp.

## 2. Vòng đời của Stream pipeline

Một pipeline thường có ba phần:

1. **Nguồn dữ liệu:** collection, mảng, nguồn được tạo bằng Stream API hoặc nguồn có thể đọc tuần tự.
2. **Các phép trung gian:** filter(), map(), distinct(), limit() và các phép tương tự. Chúng tạo pipeline tiếp nối và thường được thực hiện lười (lazy).
3. **Phép kết thúc:** forEach(), collect(), count(), reduce(), findFirst() hoặc iterator(). Phép này kích hoạt việc duyệt pipeline và tiêu thụ Stream.

~~~java
List<Integer> numbers = Arrays.asList(2, 5, 8, 11, 14);

long count = numbers.stream()             // Nguồn
        .filter(number -> number % 2 == 0) // Trung gian
        .map(number -> number * 10)        // Trung gian
        .count();                          // Kết thúc

System.out.println(count); // 3
~~~

Các phép trung gian thường chưa duyệt dữ liệu ngay khi được gọi. Trong ví dụ, filter() và map() mô tả công việc; count() mới kích hoạt pipeline. Khi thực thi, Stream có thể kết hợp các bước để xử lý từng phần tử qua nhiều phép liên tiếp thay vì phải tạo collection tạm sau mỗi bước.

Một Stream chỉ được tiêu thụ một lần. Sau một thao tác kết thúc, không được gọi thêm thao tác khác trên cùng Stream. Nếu cần chạy lại cùng logic trên một collection, hãy tạo Stream mới từ nguồn:

~~~java
List<String> names = Arrays.asList("An", "Bình", "Chi");

long total = names.stream().count();
long longNames = names.stream()
        .filter(name -> name.length() > 2)
        .count();
~~~

Ở đây, mỗi lời gọi stream() tạo một Stream mới. Việc gọi count() lần đầu không làm cho collection names mất khả năng duyệt; chỉ Stream được tạo cho lần gọi đó đã bị tiêu thụ.

## 3. So sánh Iterator và Stream

| Khía cạnh | Iterator | Stream |
|---|---|---|
| Cách duyệt | Bên ngoài; mã gọi yêu cầu từng phần tử | Bên trong; thư viện điều phối việc duyệt |
| Trạng thái | Có con trỏ và trạng thái lượt duyệt rõ ràng | Pipeline mô tả phép xử lý; không cung cấp con trỏ cho mã gọi |
| Điều khiển từng bước | Có thể kiểm tra, xử lý, rồi quyết định có gọi next() tiếp hay không | Thường mô tả phép xử lý trên cả pipeline; không điều khiển trực tiếp từng bước |
| Biến đổi dữ liệu | Mã gọi tự viết logic trong vòng lặp | Có các phép như filter(), map(), flatMap() |
| Cập nhật collection | Iterator.remove() có thể hỗ trợ xóa phần tử vừa trả về; ListIterator có thêm thao tác cập nhật | Không cung cấp thao tác sửa nguồn qua pipeline; nên tránh làm thay đổi nguồn trong lúc pipeline đang chạy |
| Thực thi | Xảy ra khi mã gọi yêu cầu next() hoặc forEachRemaining() | Phép trung gian thường lười; phép kết thúc kích hoạt pipeline |
| Dừng sớm | Dùng break hoặc không gọi next() nữa | Dùng các phép ngắn mạch như findFirst(), anyMatch() hoặc limit() |
| Duyệt song song | Người gọi phải tự tổ chức việc chia sẻ hoặc phân chia công việc | Có thể chạy pipeline song song nếu nguồn và phép xử lý phù hợp |
| Dùng lại | Tạo iterator mới để bắt đầu lượt duyệt mới | Stream đã kết thúc không dùng lại được; tạo Stream mới từ nguồn |

Hai API giải quyết những nhu cầu khác nhau. Iterator phù hợp khi thuật toán cần phản ứng với từng phần tử và thay đổi quyết định dựa trên trạng thái hiện tại. Stream phù hợp khi phép xử lý có thể diễn đạt thành một chuỗi biến đổi hoặc truy vấn dữ liệu.

## 4. Khi cần điều khiển con trỏ: Iterator và ListIterator

### Xóa phần tử an toàn qua Iterator

Nếu cần xóa phần tử ngay trong lượt duyệt, hãy dùng remove() của chính Iterator khi iterator đó hỗ trợ thao tác này:

~~~java
List<String> names = new ArrayList<>(
        Arrays.asList("An", "  ", "Bình", "", "Chi"));

Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.trim().isEmpty()) {
        iterator.remove();
    }
}

System.out.println(names); // [An, Bình, Chi]
~~~

remove() xóa phần tử được trả về bởi lần gọi next() gần nhất. Mỗi phần tử đã trả về chỉ có thể bị xóa một lần trước khi gọi next() tiếp. Nếu iterator không hỗ trợ xóa, lời gọi remove() sẽ ném UnsupportedOperationException. Vì vậy, không nên giả định mọi Iterator đều cho phép cập nhật.

Không nên thay thế cách trên bằng việc gọi names.remove(name) trong vòng lặp đang dùng iterator. Thao tác đó sửa cấu trúc collection từ bên ngoài iterator; với nhiều collection thông dụng, iterator có thể phát hiện thay đổi và ném ConcurrentModificationException.

### Duyệt hai chiều và cập nhật bằng ListIterator

ListIterator dành cho List. Ngoài next() và hasNext(), nó có previous() và hasPrevious() để duyệt ngược. Nó còn cung cấp nextIndex(), previousIndex(), add() và set().

~~~java
List<String> names = new ArrayList<>(
        Arrays.asList("An", "Bình", "Chi"));

ListIterator<String> cursor = names.listIterator(names.size());
while (cursor.hasPrevious()) {
    System.out.println(cursor.previous());
}
~~~

ListIterator bắt đầu ở cuối danh sách trong ví dụ, vì vậy previous() lần lượt trả về Chi, Bình rồi An. add() chèn tại vị trí con trỏ; set() thay thế phần tử vừa được trả về bởi next() hoặc previous(). Các thao tác set() và remove() cần có một lần next() hoặc previous() phù hợp trước đó, đồng thời không được gọi lặp lại khi chưa di chuyển con trỏ.

Nếu yêu cầu chỉ là đọc, lọc hoặc biến đổi dữ liệu, việc dùng ListIterator thường tạo thêm trạng thái mà thuật toán không cần. Hãy chọn API đơn giản nhất đáp ứng được yêu cầu.

## 5. Khi cần mô tả phép xử lý: Stream

### Lọc, biến đổi và thu thập

~~~java
List<String> names = Arrays.asList(
        "An", "Bình", "Chi", "Dũng", "Hà");

List<String> labels = names.stream()
        .filter(name -> name.length() >= 3)
        .map(name -> "Xin chào " + name)
        .collect(Collectors.toList());
~~~

Mỗi phép trung gian có một trách nhiệm rõ ràng: filter() quyết định phần tử có được đi tiếp hay không; map() chuyển phần tử thành giá trị khác. collect() gom các giá trị đã xử lý thành một collection. Cách viết này hữu ích khi các bước biến đổi có thể tách thành những phép nhỏ, ít tác dụng phụ.

### Dừng sớm khi đã tìm thấy kết quả

~~~java
Optional<String> firstLongName = names.stream()
        .filter(name -> name.length() >= 4)
        .findFirst();

firstLongName.ifPresent(System.out::println);
~~~

findFirst() là thao tác ngắn mạch (short-circuiting): khi đã tìm được phần tử đầu tiên theo thứ tự gặp của nguồn có thứ tự, Stream có thể dừng mà không xử lý hết nguồn. Các thao tác anyMatch(), allMatch(), noneMatch() và limit() cũng có thể giới hạn lượng công việc cần thực hiện.

Iterator cũng có thể dừng sớm, nhưng mã gọi phải tự viết điều kiện dừng:

~~~java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.length() >= 4) {
        System.out.println(name);
        break;
    }
}
~~~

Hai đoạn mã có thể phục vụ cùng mục tiêu. Stream diễn đạt điều kiện tìm kiếm; Iterator thể hiện rõ thời điểm mã gọi lấy từng phần tử và thoát vòng lặp.

## 6. Thay đổi collection và duyệt đồng thời

### Iterator không tự động an toàn khi có nhiều luồng

Iterator của các collection thông dụng như ArrayList không mặc nhiên an toàn khi nhiều luồng cùng đọc và ghi. Nhiều iterator của collection thông dụng có cơ chế fail-fast: nếu cấu trúc collection bị thay đổi ngoài iterator trong lúc duyệt, thao tác tiếp theo có thể ném ConcurrentModificationException.

Fail-fast chỉ là cơ chế phát hiện lỗi theo hướng best-effort, không phải bảo đảm đồng bộ hóa và không phải cách kiểm tra an toàn luồng. Không được dựa vào việc ngoại lệ chắc chắn sẽ xuất hiện để bảo vệ dữ liệu. Khi cần cập nhật trong cùng lượt duyệt, dùng thao tác được iterator hỗ trợ. Khi nhiều luồng truy cập, chọn cấu trúc dữ liệu đồng thời hoặc đồng bộ hóa theo đúng phạm vi thao tác.

Một số collection đồng thời có iterator với hợp đồng khác. Chẳng hạn, iterator của ConcurrentHashMap thường là weakly consistent: nó có thể quan sát một phần thay đổi xảy ra sau khi iterator được tạo mà không ném ConcurrentModificationException. CopyOnWriteArrayList cung cấp lượt duyệt dựa trên snapshot tại thời điểm tạo iterator; các cập nhật sau đó không xuất hiện trong lượt duyệt hiện tại. Cần đọc hợp đồng của collection cụ thể thay vì suy ra hành vi từ tên Iterator.

### Stream yêu cầu nguồn ổn định trong lúc xử lý

Các phép xử lý Stream nên không can thiệp vào nguồn dữ liệu (non-interfering) và thường nên không có trạng thái thay đổi giữa các lần gọi (stateless). Tránh sửa collection nguồn bên trong filter(), map() hoặc một phép xử lý khác của pipeline:

~~~java
// Không nên: sửa chính collection nguồn trong lúc Stream đang duyệt.
List<Integer> numbers = new ArrayList<>(Arrays.asList(1, 2, 3));

numbers.stream().forEach(number -> {
    if (number % 2 == 0) {
        numbers.remove(number);
    }
});
~~~

Đoạn mã trên vi phạm nguyên tắc không can thiệp vào nguồn và có thể dẫn đến hành vi không mong muốn hoặc ConcurrentModificationException. Nếu mục tiêu là lọc ra một danh sách mới, hãy dùng filter() rồi collect(). Nếu mục tiêu là xóa trực tiếp, có thể dùng Iterator.remove() hoặc removeIf() khi collection hỗ trợ và điều kiện phù hợp.

~~~java
List<Integer> numbers = new ArrayList<>(Arrays.asList(1, 2, 3, 4));
numbers.removeIf(number -> number % 2 == 0);
~~~

### Cẩn trọng với Stream song song

Stream có thể chuyển sang xử lý song song bằng parallelStream() hoặc parallel(). Khi đó, thư viện có thể chia nguồn thành nhiều phần và xử lý chúng trên nhiều luồng. Điều này hữu ích khi nguồn có thể chia tốt và mỗi phần tử cần lượng tính toán đủ lớn, nhưng không bảo đảm chương trình sẽ nhanh hơn.

Trong pipeline song song:

- Không cập nhật một biến hoặc collection dùng chung từ nhiều phép xử lý nếu chưa có cơ chế phối hợp an toàn.
- Không giả định thứ tự thực thi giống thứ tự phần tử trong nguồn. Nếu cần giữ thứ tự kết quả khi thực hiện thao tác cuối, cân nhắc forEachOrdered() hoặc một phép thu thập có hợp đồng thứ tự phù hợp.
- Chú ý chi phí chia nguồn, phối hợp luồng và ghép kết quả. Với tác vụ nhỏ, tuần tự thường đơn giản và có thể hiệu quả hơn.

~~~java
int totalLength = names.parallelStream()
        .mapToInt(String::length)
        .sum();
~~~

Ví dụ này dùng phép tổng hợp có sẵn thay vì cộng dồn vào một biến bên ngoài. Các phép tổng hợp như sum(), count() và reduce() thường dễ kết hợp an toàn hơn cách cập nhật trạng thái dùng chung trong forEach().

## 7. Kết nối Iterator và Stream

Hai API có thể chuyển đổi qua lại trong một số trường hợp.

### Từ Iterable sang Stream

Iterable cung cấp spliterator(), và StreamSupport có thể tạo Stream từ Spliterator đó:

~~~java
Iterable<String> source = Arrays.asList("An", "Bình", "Chi");

Stream<String> stream =
        StreamSupport.stream(source.spliterator(), false);

List<String> result = stream
        .filter(name -> name.length() >= 3)
        .collect(Collectors.toList());
~~~

Tham số false yêu cầu Stream tuần tự; dùng true để yêu cầu Stream song song. Spliterator mô tả cách duyệt và, nếu có thể, cách chia nguồn thành các phần. Đây là cơ chế quan trọng giúp Stream xử lý nguồn dữ liệu và hỗ trợ thực thi song song.

### Từ Stream sang Iterator

Khi cần dùng một thư viện hoặc thuật toán nhận Iterator, có thể lấy iterator() từ Stream:

~~~java
Iterator<String> iterator = names.stream()
        .filter(name -> name.length() >= 3)
        .iterator();

while (iterator.hasNext()) {
    System.out.println(iterator.next());
}
~~~

Lời gọi iterator() kết thúc việc xây dựng pipeline và trả về iterator để tiêu thụ các phần tử. Stream gốc được xem là đã tiêu thụ; không tiếp tục gọi collect(), count() hoặc một thao tác kết thúc khác trên cùng Stream.

Chỉ chuyển đổi khi ranh giới API thực sự cần thiết. Nếu toàn bộ logic đang là một pipeline, giữ nó trong Stream thường dễ đọc hơn. Nếu thuật toán cần điều khiển con trỏ, giữ Iterator thường trực tiếp hơn.

## 8. Các trường hợp biên cần kiểm tra

| Trường hợp | Với Iterator | Với Stream |
|---|---|---|
| Nguồn rỗng | hasNext() trả về false; gọi next() vẫn là lỗi và ném NoSuchElementException | Các phép như count() trả về 0; findFirst() trả về Optional rỗng |
| Dừng trước cuối nguồn | Ngừng gọi next() hoặc thoát vòng lặp | Dùng findFirst(), anyMatch(), limit() hoặc thao tác ngắn mạch phù hợp |
| Tiêu thụ lần thứ hai | Tạo iterator mới từ nguồn nếu muốn duyệt lại | Tạo Stream mới; Stream đã có thao tác kết thúc không được tái sử dụng |
| Xóa trong lúc duyệt | Chỉ dùng remove() nếu iterator hỗ trợ và tuân thủ thứ tự gọi | Không sửa nguồn bên trong pipeline; cân nhắc filter() để tạo kết quả mới hoặc removeIf() để xóa |
| Nguồn thay đổi từ nơi khác | Hành vi tùy hợp đồng collection; iterator fail-fast có thể ném ngoại lệ | Tránh can thiệp vào nguồn trong lúc pipeline chạy; hành vi tùy nguồn và cách thay đổi |
| Nguồn lớn hoặc vô hạn | Có thể lấy từng phần tử và tự quyết định dừng | Dùng thao tác ngắn mạch như limit() hoặc findFirst() để giới hạn xử lý |

Một số quy tắc cần nhớ:

- Luôn kiểm tra hasNext() trước khi gọi next() trong vòng lặp thông thường. Nếu không còn phần tử, next() ném NoSuchElementException.
- Không gọi Iterator.remove() trước next(), hoặc gọi remove() hai lần liên tiếp mà chưa có lần next() mới.
- Không dùng lại Stream sau thao tác kết thúc, kể cả khi thao tác đó chỉ đếm hoặc tìm kiếm.
- Không giả định mọi nguồn có thứ tự. findFirst() có ý nghĩa theo thứ tự gặp khi nguồn có encounter order; findAny() cho phép chọn phần tử bất kỳ và có thể phù hợp hơn với xử lý song song.
- Với Stream đọc tài nguyên như tệp, cần đóng tài nguyên theo hợp đồng API, thường bằng try-with-resources. Ví dụ Files.lines() trả về Stream gắn với tài nguyên tệp.

## 9. Chọn API theo yêu cầu

| Nhu cầu | Lựa chọn phù hợp | Lý do |
|---|---|---|
| Duyệt từng phần tử và quyết định ngay có tiếp tục hay không | Iterator | Mã gọi kiểm soát trực tiếp con trỏ và điều kiện dừng |
| Xóa phần tử hiện tại trong lượt duyệt | Iterator | remove() có hợp đồng rõ ràng cho phần tử vừa trả về, nếu được hỗ trợ |
| Duyệt List theo hai chiều hoặc chèn/thay thế tại vị trí con trỏ | ListIterator | Cung cấp thao tác tiến, lùi và cập nhật dành cho List |
| Lọc, ánh xạ, nhóm hoặc tổng hợp dữ liệu | Stream | Pipeline thể hiện trực tiếp các phép xử lý |
| Tìm phần tử thỏa điều kiện và dừng sớm | Stream hoặc Iterator | Stream có findFirst()/anyMatch(); Iterator cho phép break rõ ràng |
| Tích hợp API chỉ nhận Iterator | Iterator | Đáp ứng trực tiếp hợp đồng đầu vào |
| Xử lý nguồn có thể chia song song bằng các phép tổng hợp phù hợp | Stream | Spliterator và Stream API hỗ trợ điều phối việc chia nguồn |

Một cách ra quyết định thực tế:

1. Nếu thuật toán cần biết và điều khiển vị trí hiện tại, bắt đầu với Iterator.
2. Nếu mục tiêu là mô tả biến đổi hoặc truy vấn dữ liệu, bắt đầu với Stream.
3. Nếu cần sửa collection trong lúc duyệt, kiểm tra hợp đồng cập nhật của Iterator, ListIterator hoặc collection trước khi chọn.
4. Nếu cân nhắc chạy song song, trước hết bảo đảm phép xử lý không can thiệp vào nguồn và không phụ thuộc trạng thái dùng chung thiếu đồng bộ.

Không nên chọn Stream chỉ vì mã ngắn hơn, cũng không nên dùng Iterator cho một pipeline nhiều phép biến đổi đơn giản. Ưu tiên API làm rõ ý định và giữ đúng hợp đồng của nguồn dữ liệu.

## 10. Bài tập tự kiểm tra

1. Với một danh sách số nguyên, hãy dùng Iterator để in các số dương và dừng ngay khi gặp số 0. Giải thích phần tử 0 có được in hay không.
2. Viết lại yêu cầu lọc số dương và chuyển mỗi số thành bình phương bằng Stream. Chỉ ra các phép trung gian và phép kết thúc.
3. Tạo một danh sách chuỗi có cả chuỗi rỗng. Xóa chuỗi rỗng bằng Iterator.remove(), sau đó giải thích vì sao gọi trực tiếp list.remove() bên trong vòng lặp iterator có thể gây lỗi.
4. Từ một Stream đã gọi count(), thử gọi thêm findFirst(). Giải thích vì sao không được tái sử dụng Stream đó và cách sửa.
5. So sánh Iterator của ArrayList với iterator của CopyOnWriteArrayList khi collection bị thay đổi sau khi bắt đầu duyệt. Tra cứu hợp đồng của từng collection và nêu ảnh hưởng tới kết quả quan sát được.

## Kết luận

Iterator biểu diễn một lượt duyệt có con trỏ mà mã gọi điều khiển. Stream biểu diễn một pipeline xử lý mà thư viện điều phối. Hai API có thể cùng đọc một nguồn dữ liệu, nhưng khác nhau về quyền điều khiển, khả năng cập nhật, vòng đời và cách thực thi. Chọn đúng mô hình giúp thuật toán dễ hiểu hơn, đồng thời tránh lỗi do sửa collection trong lúc duyệt hoặc tiêu thụ Stream sai cách.
