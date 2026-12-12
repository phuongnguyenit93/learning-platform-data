# Giới hạn sửa đổi collection trong vòng lặp for-each

Vòng lặp **for-each** giúp duyệt collection ngắn gọn, nhưng Client không nhìn thấy Iterator mà Java dùng bên dưới. Vì vậy, khi vòng lặp đang chạy, việc thêm hoặc xóa phần tử trực tiếp qua collection có thể làm lượt duyệt mất nhất quán hoặc khiến Iterator fail-fast ném **ConcurrentModificationException**.

Muốn sửa collection trong lúc duyệt, trước hết cần xác định thay đổi đó có làm thay đổi cấu trúc hay chỉ cập nhật giá trị của phần tử. Với thao tác xóa hoặc thêm phần tử, hãy dùng giao thức sửa đổi được collection hỗ trợ, như **Iterator.remove()**, **ListIterator.add()**, hoặc hoãn thay đổi đến sau vòng lặp. Với thao tác chỉ thay thế giá trị, hãy chọn API phù hợp và hiểu rõ phần tử nào của lượt duyệt sẽ quan sát giá trị mới.

## for-each trên Collection sử dụng Iterator ẩn

Khi nguồn dữ liệu triển khai **Iterable<E>**, vòng lặp for-each được Java chuyển thành thao tác lấy Iterator, kiểm tra hasNext() và gọi next(). Ví dụ:

~~~java
for (String name : names) {
    System.out.println(name);
}
~~~

Về ý nghĩa, đoạn mã tương đương với:

~~~java
for (Iterator<String> iterator = names.iterator();
        iterator.hasNext(); ) {
    String name = iterator.next();
    System.out.println(name);
}
~~~

Iterator được tạo tự động và biến điều khiển không xuất hiện trong mã nguồn. Client có thể đọc và xử lý từng phần tử, nhưng không thể gọi **iterator.remove()** trên Iterator ẩn đó. Đây là giới hạn quan trọng khi vòng lặp cần xóa phần tử hiện tại.

Lưu ý: for-each trên **mảng** được triển khai bằng chỉ số mảng, không phải Iterator. Nội dung bài này tập trung vào collection triển khai Iterable như List, Set và các view của Map.

## Phân biệt thay đổi cấu trúc và cập nhật giá trị

Không phải mọi thay đổi đều có cùng tác động đến Iterator:

| Loại thay đổi | Ví dụ | Tác động thường gặp |
| --- | --- | --- |
| Thay đổi cấu trúc | Thêm phần tử, xóa phần tử, xóa toàn bộ collection | Thay đổi số phần tử hoặc cách tổ chức các phần tử; Iterator fail-fast có thể phát hiện và ném ConcurrentModificationException. |
| Thay thế giá trị tại vị trí có sẵn | Gọi **List.set(index, value)** trên ArrayList | Không làm thay đổi kích thước hoặc cấu trúc; thao tác set của ArrayList không làm tăng modCount. |
| Thay đổi trạng thái bên trong một đối tượng | Gọi **person.setActive(false)** trên đối tượng đang nằm trong List | Không thay đổi cấu trúc List; các lượt đọc sau có thể quan sát trạng thái đối tượng đã đổi. |
| Gán lại biến vòng lặp | Viết **name = name.trim()** trong thân for-each | Chỉ gán biến cục bộ của lần lặp; không thay thế phần tử trong collection. |

Khái niệm “thay đổi cấu trúc” phụ thuộc vào hợp đồng của collection. Ví dụ, ArrayList xem việc thêm, xóa hoặc thay đổi kích thước là sửa đổi cấu trúc; gọi set để thay phần tử tại một chỉ số hiện có không phải sửa đổi cấu trúc. Không nên suy rộng chi tiết nội bộ của một lớp sang mọi collection.

Việc cập nhật trường bên trong đối tượng không làm thay đổi cấu trúc collection, nhưng vẫn có thể ảnh hưởng đến logic nghiệp vụ. Nếu nhiều luồng cùng đọc và ghi đối tượng đó, cần có cơ chế đồng bộ thích hợp.

## Vì sao xóa trực tiếp trong for-each có thể gây lỗi?

Ví dụ sau có vấn đề:

~~~java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "", "Binh", "", "Chi"));

for (String name : names) {
    if (name.isBlank()) {
        names.remove(name);
    }
}
~~~

for-each đang dùng Iterator của ArrayList. Lệnh **names.remove(name)** thay đổi cấu trúc List bên ngoài Iterator. Iterator giữ thông tin về phiên bản cấu trúc tại thời điểm tạo; khi phát hiện phiên bản đã thay đổi, nó có thể ném ConcurrentModificationException trong một thao tác duyệt tiếp theo.

Không nên dựa vào việc đoạn mã có ném ngoại lệ trong mọi trường hợp. Cơ chế fail-fast của các collection như ArrayList chỉ mang tính **best-effort**. Tùy vị trí phần tử bị xóa và số bước còn lại, một lượt duyệt có thể kết thúc mà không có lần next() tiếp theo để phát hiện sửa đổi. Việc không thấy ngoại lệ không làm cho cách sửa collection này trở thành hợp lệ hoặc đáng tin cậy.

Fail-fast nhằm phát hiện lỗi sử dụng phổ biến trong quá trình phát triển. **ConcurrentModificationException không phải cơ chế đồng bộ luồng và không bảo đảm an toàn khi nhiều luồng cùng truy cập.**

## Cách 1: Dùng Iterator tường minh để xóa phần tử hiện tại

Nếu muốn xóa phần tử vừa được đọc, hãy lấy Iterator trực tiếp và gọi remove() trên chính Iterator đó:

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

Iterator chịu trách nhiệm cập nhật collection và trạng thái cursor. Với ArrayList, khi xóa phần tử, các phần tử phía sau dịch sang trái; Iterator điều chỉnh vị trí tiếp theo để không bỏ qua phần tử vừa dịch chuyển.

**remove() là thao tác tùy chọn** của Iterator. Nếu Iterator không hỗ trợ xóa, lời gọi ném UnsupportedOperationException. Nếu Iterator hỗ trợ xóa, Client phải gọi next() thành công trước và chỉ được xóa một lần cho phần tử vừa trả về. Gọi remove() trước next() hoặc gọi hai lần liên tiếp mà chưa next() mới sẽ ném IllegalStateException.

## Cách 2: Dùng ListIterator khi cần thêm hoặc thay thế trong lúc duyệt

Giao diện **Iterator<E>** chỉ định nghĩa thao tác remove() tùy chọn. Nếu Client cần chèn phần tử tại vị trí con trỏ hoặc thay thế phần tử vừa lấy, ListIterator cung cấp thêm **add(E)** và **set(E)**:

~~~java
List<String> steps = new ArrayList<>(
    Arrays.asList("Plan", "Build", "Review"));

ListIterator<String> iterator = steps.listIterator();
while (iterator.hasNext()) {
    String step = iterator.next();
    if (step.equals("Build")) {
        iterator.set("Implement");
        iterator.add("Test");
    }
}

System.out.println(steps); // [Plan, Implement, Test, Review]
~~~

ListIterator quản lý thay đổi thông qua chính lượt duyệt. add() chèn phần tử tại vị trí con trỏ; sau khi thêm, con trỏ nằm sau phần tử mới. set() thay thế phần tử được trả về gần nhất bởi next() hoặc previous(). Các thao tác này chỉ có thể dùng nếu ListIterator cụ thể hỗ trợ sửa đổi.

ListIterator chỉ có trên List. Với Set hoặc các collection khác không cung cấp ListIterator, hãy dùng API tương ứng hoặc ghi nhận thay đổi để áp dụng sau lượt duyệt.

## Cách 3: Dùng removeIf() khi chỉ cần xóa theo điều kiện

Nếu yêu cầu chỉ là loại bỏ mọi phần tử thỏa một điều kiện, **Collection.removeIf(Predicate)** thường rõ ràng và ngắn gọn hơn việc tự viết vòng lặp:

~~~java
List<String> names = new ArrayList<>(
    Arrays.asList("An", "", "Binh", "", "Chi"));

boolean changed = names.removeIf(String::isBlank);

System.out.println(changed); // true
System.out.println(names);   // [An, Binh, Chi]
~~~

removeIf nhận một Predicate và collection thực hiện thao tác loại bỏ. Kết quả boolean cho biết collection có bị thay đổi hay không. Đây là lựa chọn phù hợp khi không cần dừng sớm, không cần xử lý xen kẽ phức tạp và không cần giữ cursor sau khi xóa.

Predicate nên chỉ quyết định phần tử có cần xóa hay không. Không gọi thêm thao tác thêm hoặc xóa trên chính collection từ bên trong predicate; làm vậy có thể gây sửa đổi lồng nhau và khiến kết quả phụ thuộc vào cách collection triển khai removeIf().

## Cách 4: Hoãn thay đổi đến sau vòng lặp

Khi cần thêm phần tử, hoặc thao tác sửa đổi phức tạp hơn khả năng của Iterator, hãy ghi nhận thay đổi trong một collection phụ rồi áp dụng sau khi lượt duyệt kết thúc:

~~~java
List<String> tasks = new ArrayList<>(
    Arrays.asList("Plan", "Build", "Review"));
List<String> additions = new ArrayList<>();

for (String task : tasks) {
    if (task.equals("Build")) {
        additions.add("Test");
    }
}

tasks.addAll(additions);
System.out.println(tasks); // [Plan, Build, Review, Test]
~~~

Tương tự, có thể ghi nhận các khóa hoặc định danh cần xóa rồi gọi removeIf() sau vòng lặp:

~~~java
Set<String> idsToRemove = new HashSet<>();

for (Order order : orders) {
    if (order.isCancelled()) {
        idsToRemove.add(order.id());
    }
}

orders.removeIf(order -> idsToRemove.contains(order.id()));
~~~

Cách làm này tách quyết định nghiệp vụ khỏi thao tác thay đổi cấu trúc. Nó cũng hữu ích khi mỗi phần tử cần được kiểm tra bằng nhiều điều kiện hoặc thay đổi phải được áp dụng theo một thứ tự cụ thể.

## Gán lại biến for-each không thay thế phần tử

Biến khai báo trong for-each là biến cục bộ nhận giá trị của phần tử hiện tại. Gán lại biến đó không cập nhật collection:

~~~java
List<String> names = new ArrayList<>(
    Arrays.asList(" an ", " binh "));

for (String name : names) {
    name = name.trim();
}

System.out.println(names); // [ an ,  binh ]
~~~

Sau vòng lặp, List vẫn chứa các chuỗi ban đầu. Muốn thay thế phần tử trong List, hãy dùng ListIterator.set(), dùng chỉ số với List nếu thuật toán phù hợp, hoặc tạo collection mới chứa các giá trị đã biến đổi:

~~~java
List<String> normalized = new ArrayList<>();
for (String name : names) {
    normalized.add(name.trim());
}
~~~

Nếu phần tử là một đối tượng có thể thay đổi, gọi setter trên chính đối tượng sẽ thay đổi trạng thái đối tượng mà List đang tham chiếu đến. Điều đó khác với việc gán lại biến vòng lặp và khác với việc thay đổi cấu trúc List.

## Lồng nhiều vòng lặp và nhiều Iterator

Khi có hai Iterator cùng duyệt một collection, một Iterator sửa đổi cấu trúc có thể làm Iterator còn lại trở nên lỗi thời. Ví dụ:

~~~java
Iterator<String> first = names.iterator();
Iterator<String> second = names.iterator();

if (first.hasNext()) {
    first.next();
    first.remove();
}

// second có thể ném ConcurrentModificationException
// ở thao tác duyệt tiếp theo nếu collection fail-fast.
~~~

Tương tự, sửa collection trong vòng lặp ngoài khi vòng lặp trong đang duyệt cùng collection có thể làm lượt duyệt còn lại thất bại. Nếu cần so sánh từng cặp phần tử, hãy tránh thay đổi cấu trúc trong cả hai vòng lặp; ghi nhận các thay đổi rồi áp dụng sau khi mọi lượt duyệt hoàn tất.

Nếu hai lượt duyệt chỉ đọc, mỗi Iterator có trạng thái cursor riêng. Tuy nhiên, trạng thái cursor độc lập không đồng nghĩa collection có thể được sửa đồng thời an toàn.

## Collection có chính sách duyệt đặc biệt

Không phải mọi collection đều dùng fail-fast:

- **ArrayList**, **HashSet** và nhiều collection thông thường có Iterator fail-fast. Sửa đổi cấu trúc ngoài Iterator có thể được phát hiện và báo ConcurrentModificationException.
- **CopyOnWriteArrayList** tạo Iterator dựa trên snapshot tại thời điểm tạo. Thay đổi collection sau đó không xuất hiện trong lượt duyệt hiện tại; Iterator không hỗ trợ remove().
- **ConcurrentHashMap** cung cấp Iterator weakly consistent. Lượt duyệt có thể phản ánh một số thay đổi đồng thời theo hợp đồng của lớp, nhưng không phải snapshot chính xác tại một thời điểm.

Chọn collection đồng thời không có nghĩa mọi thao tác nghiệp vụ tự động an toàn. Hãy đọc hợp đồng của collection và xác định Client cần snapshot, khả năng quan sát cập nhật mới hay một lượt duyệt fail-fast. Không dùng ConcurrentModificationException để phối hợp các luồng.

## Chọn cách sửa đổi phù hợp

| Yêu cầu | Cách nên dùng | Lý do |
| --- | --- | --- |
| Xóa phần tử vừa đọc | Iterator.remove() | Thao tác xóa gắn với trạng thái Iterator hiện tại. |
| Thêm hoặc thay thế phần tử tại cursor của List | ListIterator.add() hoặc set() | Collection được cập nhật thông qua giao thức duyệt hai chiều. |
| Xóa mọi phần tử thỏa một điều kiện | Collection.removeIf() | Thể hiện trực tiếp thao tác lọc và xóa. |
| Thêm phần tử sau khi kiểm tra các phần tử hiện tại | Gom vào collection phụ rồi addAll() sau vòng lặp | Tránh thay đổi cấu trúc trong lượt duyệt đang chạy. |
| Xóa theo nhiều điều kiện hoặc theo khóa | Ghi nhận định danh rồi removeIf() sau vòng lặp | Tách quá trình xác định khỏi quá trình thay đổi cấu trúc. |
| Chỉ cập nhật trạng thái đối tượng | Gọi phương thức trên đối tượng nếu hợp đồng cho phép | Không làm thay đổi cấu trúc collection, nhưng vẫn cần xem xét an toàn luồng. |

## Các trường hợp biên cần kiểm tra

Khi viết vòng lặp có thao tác sửa đổi, hãy kiểm tra các trường hợp sau:

| Trường hợp | Điều cần xác minh |
| --- | --- |
| Collection rỗng | Vòng lặp không chạy; thao tác sau vòng lặp vẫn hợp lệ. |
| Không có phần tử thỏa điều kiện | Collection giữ nguyên; không có sửa đổi cấu trúc ngoài ý muốn. |
| Tất cả phần tử đều cần xóa | Collection trở thành rỗng; size và trạng thái iterator đúng. |
| Xóa phần tử đầu, giữa và cuối | Không bỏ qua phần tử kế tiếp hoặc xóa nhầm phần tử. |
| Xóa hai phần tử liền nhau | Iterator tiếp tục đúng sau lần xóa đầu. |
| Gọi Iterator.remove() sai trạng thái | Xác minh IllegalStateException hoặc UnsupportedOperationException đúng hợp đồng. |
| Thêm phần tử sau vòng lặp | Phần tử mới xuất hiện đúng một lần và đúng vị trí theo yêu cầu. |
| Sửa đổi trong nhiều Iterator | Xác minh chính sách fail-fast hoặc chính sách đồng thời của collection. |
| Predicate của removeIf() | Predicate chỉ đánh giá phần tử, không sửa đổi collection đang được lọc. |

## Checklist trước khi sửa collection trong for-each

- Xác định vòng lặp đang duyệt collection Iterable hay mảng.
- Phân biệt thay đổi cấu trúc với thay thế giá trị hoặc cập nhật trạng thái đối tượng.
- Không thêm hoặc xóa trực tiếp qua collection trong for-each nếu Iterator đang duyệt có thể bị vô hiệu hóa.
- Dùng Iterator.remove() để xóa phần tử vừa trả về khi thao tác được hỗ trợ.
- Dùng ListIterator khi cần add hoặc set tại vị trí con trỏ của List.
- Dùng removeIf() cho thao tác lọc và xóa đơn giản.
- Hoãn thay đổi hoặc ghi nhận thay đổi vào collection phụ khi cần thêm hoặc xử lý phức tạp.
- Không xem fail-fast là bảo đảm đồng bộ hoặc an toàn đa luồng.

For-each giúp Client tập trung vào phần tử đang xử lý, còn Iterator quản lý tiến trình duyệt. Khi cần thay đổi collection, hãy chọn đúng giao thức để giữ trạng thái cursor và cấu trúc dữ liệu nhất quán. Điều đó giúp tránh lỗi duyệt, tránh bỏ sót phần tử và làm rõ chính sách sửa đổi mà Client đang sử dụng.
