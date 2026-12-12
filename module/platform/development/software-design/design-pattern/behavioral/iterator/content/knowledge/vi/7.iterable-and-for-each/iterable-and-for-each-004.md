# Phân biệt for-each trên mảng với for-each trên Iterable

Java có cùng một cú pháp **for-each** để duyệt mảng và các đối tượng triển khai **Iterable<T>**, nhưng cơ chế bên dưới khác nhau. Với mảng, vòng lặp đi qua các chỉ số từ đầu đến cuối. Với **Iterable**, vòng lặp lấy một **Iterator<T>** rồi gọi **hasNext()** và **next()** để duyệt.

Sự khác biệt này quan trọng khi thiết kế API. Mảng không tự triển khai **Iterable**, dù ta có thể dùng vòng **for-each** trên cả hai. Một phương thức nhận **Iterable<T>** không thể nhận trực tiếp một mảng **T[]**. Ngoài ra, thứ tự duyệt, cách thay đổi dữ liệu trong lúc duyệt, khả năng tạo lượt duyệt mới và hành vi với null còn phụ thuộc vào loại nguồn dữ liệu.

Bài học này giải thích cách Java xử lý hai dạng **for-each**, so sánh đặc tính của chúng và hướng dẫn chọn kiểu đầu vào phù hợp khi xây dựng API duyệt tuần tự.

## 1. Cùng cú pháp, hai cơ chế duyệt

### 1.1. for-each trên mảng

Với mảng, Java duyệt theo chỉ số. Ví dụ:

~~~java
String[] names = {"An", "Binh", "Chi"};

for (String name : names) {
    System.out.println(name);
}
~~~

Về mặt ý nghĩa, vòng lặp tương đương với cách viết tường minh sau:

~~~java
String[] names = {"An", "Binh", "Chi"};

for (int index = 0; index < names.length; index++) {
    String name = names[index];
    System.out.println(name);
}
~~~

Không cần tạo **Iterator** cho mảng. Vị trí hiện tại được biểu diễn bằng biến chỉ số của vòng lặp. Thứ tự duyệt là từ chỉ số 0 đến chỉ số cuối cùng.

### 1.2. for-each trên Iterable

Một đối tượng có thể dùng trực tiếp trong **for-each** nếu kiểu của nó là **Iterable** hoặc kiểu con của **Iterable**:

~~~java
List<String> names = Arrays.asList("An", "Binh", "Chi");

for (String name : names) {
    System.out.println(name);
}
~~~

Vòng lặp này sử dụng iterator. Có thể hiểu nó tương đương với:

~~~java
List<String> names = Arrays.asList("An", "Binh", "Chi");
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    System.out.println(name);
}
~~~

Mỗi lượt duyệt lấy một iterator từ **iterator()**. Iterator quyết định phần tử tiếp theo là gì và giữ trạng thái của lượt duyệt.

### 1.3. Quy tắc chuyển đổi của ngôn ngữ Java

Java Language Specification mô tả **for-each** như một dạng cú pháp rút gọn. Khi biểu thức ở bên phải dấu hai chấm có kiểu mảng, vòng lặp được diễn giải theo cách truy cập chỉ số. Khi kiểu đó là **Iterable**, vòng lặp được diễn giải theo cách dùng iterator.

Mô hình khái quát:

~~~java
// Trường hợp mảng: biểu thức mảng được giữ trong biến tạm.
String[] array = getNames();
for (int index = 0; index < array.length; index++) {
    String name = array[index];
    process(name);
}

// Trường hợp Iterable: tạo một iterator cho lượt duyệt.
Iterable<String> source = getNameSource();
for (Iterator<String> iterator = source.iterator();
     iterator.hasNext();) {
    String name = iterator.next();
    process(name);
}
~~~

Đây là cách diễn giải để hiểu ngữ nghĩa, không phải yêu cầu compiler phải sinh ra chính xác các câu lệnh hoặc tên biến như ví dụ. Compiler và JVM có thể tối ưu mã, nhưng hành vi quan sát được phải phù hợp với quy tắc của ngôn ngữ.

Biểu thức nguồn được đánh giá một lần khi bắt đầu vòng lặp. Vì vậy, nếu gọi một phương thức trả về mảng hoặc **Iterable**, phương thức đó không được gọi lại cho mỗi phần tử:

~~~java
for (String name : repository.loadNames()) {
    process(name);
}
~~~

Phương thức **loadNames()** được đánh giá để lấy nguồn duyệt lúc bắt đầu vòng lặp. Với nguồn **Iterable**, iterator được lấy từ đối tượng nguồn đó một lần cho lượt duyệt hiện tại.

## 2. Mảng không phải là Iterable

Mảng là kiểu dữ liệu đặc biệt của Java. Nó có thuộc tính **length** và hỗ trợ truy cập theo chỉ số, nhưng không triển khai giao diện **Iterable**.

Vì vậy, hai đoạn sau có hành vi khác nhau về kiểu:

~~~java
String[] array = {"An", "Binh"};

for (String value : array) {
    System.out.println(value); // Hợp lệ
}

Iterable<String> source = Arrays.asList(array);
for (String value : source) {
    System.out.println(value); // Hợp lệ
}
~~~

Không thể gán trực tiếp mảng cho biến **Iterable<String>**:

~~~java
String[] array = {"An", "Binh"};
Iterable<String> source = array; // Lỗi biên dịch
~~~

Nếu API cần nhận một nguồn có thể duyệt bằng iterator, có thể chuyển mảng tham chiếu thành **List** bằng **Arrays.asList(array)**. Danh sách này có kích thước cố định và được hỗ trợ bởi mảng ban đầu: thay thế phần tử bằng **set()** sẽ phản ánh vào mảng, nhưng thêm hoặc xóa phần tử sẽ không được hỗ trợ.

~~~java
String[] array = {"An", "Binh"};
List<String> view = Arrays.asList(array);

view.set(0, "Chi");
System.out.println(array[0]); // Chi
~~~

Với mảng kiểu nguyên thủy như **int[]**, **Arrays.asList(intArray)** không tạo **List<Integer>** chứa từng số nguyên. Mảng nguyên thủy được xem là một đối tượng đơn trong lời gọi varargs này. Nếu cần một **Iterable<Integer>**, hãy chuyển đổi rõ ràng hoặc cung cấp API chuyên cho kiểu nguyên thủy, chẳng hạn **IntStream**.

## 3. So sánh hành vi của hai dạng for-each

| Đặc điểm | for-each trên mảng | for-each trên Iterable |
|---|---|---|
| Cơ chế | Duyệt theo chỉ số mảng | Tạo iterator rồi gọi **hasNext()** và **next()** |
| Trạng thái vị trí | Chỉ số của vòng lặp | Trạng thái do iterator quản lý |
| Thứ tự | Tăng dần theo chỉ số | Theo hợp đồng của iterator |
| Nguồn dữ liệu | Mảng có kích thước cố định | Có thể là danh sách, tập hợp, cấu trúc tùy biến hoặc nguồn tính lười |
| Thay đổi kích thước | Không thể thay đổi độ dài mảng | Phụ thuộc collection và hợp đồng iterator |
| Xóa phần tử hiện tại | Không có thao tác xóa phần tử qua vòng lặp | Có thể dùng **Iterator.remove()** nếu iterator hỗ trợ |
| Chi phí phụ trợ | Không cần iterator | Thường có một đối tượng iterator cho mỗi lượt duyệt |
| Khả năng duyệt lại | Tạo vòng lặp mới trên cùng mảng | Gọi **iterator()** lần nữa nếu nguồn hỗ trợ nhiều lượt |

Không nên suy ra rằng **Iterable** luôn có thứ tự ổn định, hoặc mọi **Iterable** đều cho phép duyệt lại. Ví dụ, **List** thường duyệt theo thứ tự phần tử trong danh sách, **HashSet** không cam kết thứ tự lặp ổn định, còn một nguồn dữ liệu một lần có thể không hỗ trợ tạo lượt duyệt thứ hai.

## 4. Thay đổi dữ liệu trong khi for-each đang chạy

### 4.1. Mảng: độ dài cố định, phần tử vẫn có thể đổi

Độ dài mảng không thể tăng hoặc giảm sau khi tạo. Tuy nhiên, giá trị tại một vị trí vẫn có thể được gán lại:

~~~java
int[] values = {10, 20, 30};

for (int value : values) {
    if (value == 10) {
        values[2] = 99;
    }
    System.out.println(value);
}
~~~

Khi vòng lặp đi đến chỉ số 2, nó đọc giá trị hiện tại ở vị trí đó, nên ví dụ in ra 10, 20, 99. Biến **value** là biến cục bộ nhận giá trị của phần tử ở mỗi lượt. Gán lại **value** không ghi ngược vào mảng:

~~~java
int[] values = {1, 2, 3};

for (int value : values) {
    value = 0; // Chỉ đổi biến cục bộ
}

System.out.println(Arrays.toString(values)); // [1, 2, 3]
~~~

Muốn thay đổi phần tử mảng, hãy dùng chỉ số hoặc gán vào mảng thông qua một tham chiếu phù hợp.

### 4.2. Iterable: hành vi thay đổi phụ thuộc iterator

Với **Iterable**, vòng **for-each** dùng iterator của nguồn. Việc sửa collection trong khi duyệt phụ thuộc hợp đồng của collection đó.

Ví dụ với **ArrayList**, thay đổi cấu trúc trực tiếp bên ngoài iterator trong khi duyệt thường làm iterator fail-fast và có thể ném **ConcurrentModificationException**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

List<String> names = new ArrayList<>(Arrays.asList("An", "Binh", "Chi"));

for (String name : names) {
    if (name.equals("An")) {
        names.remove(name); // Có thể gây ConcurrentModificationException
    }
}
~~~

Nếu cần xóa phần tử khi duyệt, dùng iterator tường minh và **remove()** khi được hỗ trợ:

~~~java
Iterator<String> iterator = names.iterator();
while (iterator.hasNext()) {
    String name = iterator.next();
    if (name.equals("Binh")) {
        iterator.remove();
    }
}
~~~

Fail-fast là cơ chế phát hiện lỗi best-effort, không phải bảo đảm đồng bộ hóa. Không dựa vào **ConcurrentModificationException** để bảo vệ dữ liệu hoặc để xác định rằng mọi thay đổi sai đều đã được phát hiện.

Một số collection có hợp đồng khác. Iterator của **CopyOnWriteArrayList** duyệt snapshot tại thời điểm iterator được tạo; các thay đổi sau đó không xuất hiện trong lượt duyệt snapshot đó. Vì vậy, cần đọc hợp đồng của kiểu nguồn cụ thể thay vì áp đặt hành vi của **ArrayList** cho mọi **Iterable**.

## 5. Thứ tự duyệt và khả năng lặp lại

### 5.1. Thứ tự của mảng

Mảng luôn được duyệt theo thứ tự chỉ số tăng dần. Với mảng hai chiều, vòng lặp ngoài duyệt các mảng con theo chỉ số, còn vòng lặp trong duyệt phần tử của từng mảng con:

~~~java
int[][] matrix = {
    {1, 2},
    {3, 4}
};

for (int[] row : matrix) {
    for (int value : row) {
        System.out.println(value);
    }
}
~~~

Mảng hai chiều trong Java thực chất là một mảng chứa các tham chiếu đến mảng con. Các hàng có thể có độ dài khác nhau hoặc thậm chí là null, nên nếu dữ liệu không được kiểm soát, cần kiểm tra từng hàng trước khi duyệt.

### 5.2. Thứ tự của Iterable

Thứ tự của **Iterable** đến từ iterator mà nó cung cấp:

- **ArrayList** duyệt theo thứ tự chỉ số.
- **LinkedHashSet** duyệt theo thứ tự chèn được duy trì.
- **TreeSet** duyệt theo thứ tự sắp xếp của comparator hoặc thứ tự tự nhiên.
- **HashSet** không bảo đảm thứ tự duyệt ổn định.

Nếu logic nghiệp vụ phụ thuộc vào thứ tự, hãy chọn một kiểu collection có hợp đồng thứ tự phù hợp hoặc sắp xếp dữ liệu trước khi duyệt. Đừng dựa vào thứ tự tình cờ quan sát được trong một lần chạy.

### 5.3. Duyệt lại cùng một nguồn

Với mảng, mỗi vòng **for-each** mới bắt đầu từ chỉ số 0. Với **Iterable**, mỗi vòng mới gọi **iterator()** để lấy iterator mới. Tuy nhiên, **Iterable** chỉ định nghĩa khả năng cung cấp iterator; nó không tự cam kết rằng mọi lần gọi đều trả về một lượt duyệt mới, độc lập hoặc có cùng dữ liệu.

Một collection thông thường như **ArrayList** hỗ trợ nhiều lượt duyệt. Một wrapper quanh cursor của cơ sở dữ liệu hoặc luồng sự kiện có thể chỉ hỗ trợ một lượt. Nếu API yêu cầu duyệt lại, tài liệu của nguồn phải nêu rõ điều đó và implementation phải quản lý việc tạo trạng thái mới phù hợp.

Ví dụ một nguồn tự tạo có thể cung cấp iterator độc lập:

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;

final class NameSource implements Iterable<String> {
    private final String[] names;

    NameSource(String... names) {
        this.names = names.clone();
    }

    @Override
    public Iterator<String> iterator() {
        return new Iterator<String>() {
            private int cursor;

            @Override
            public boolean hasNext() {
                return cursor < names.length;
            }

            @Override
            public String next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }
                return names[cursor++];
            }
        };
    }
}
~~~

Mỗi lần gọi **iterator()** tạo một đối tượng ẩn danh có biến **cursor** riêng. Mảng **names** là dữ liệu dùng chung và được sao chép ở constructor để bảo vệ khỏi việc caller thay đổi mảng đầu vào sau khi tạo nguồn. Nếu phần tử là đối tượng mutable, việc clone mảng chỉ sao chép tham chiếu, không sao chép sâu đối tượng.

## 6. Kiểu phần tử, boxing và null

### 6.1. Mảng kiểu nguyên thủy và Iterable kiểu wrapper

Mảng kiểu nguyên thủy có thể dùng trực tiếp:

~~~java
int[] scores = {8, 9, 10};
for (int score : scores) {
    System.out.println(score);
}
~~~

Java Collections Framework dùng generic nên collection thông thường chứa **Integer**, không chứa trực tiếp **int**:

~~~java
List<Integer> scores = Arrays.asList(8, 9, 10);
for (int score : scores) {
    System.out.println(score);
}
~~~

Trong ví dụ thứ hai, mỗi phần tử **Integer** được unbox thành **int** khi gán cho biến vòng lặp. Boxing và unboxing có thể phát sinh chi phí hoặc ngoại lệ nếu phần tử là null. Với các vòng lặp số học lớn, **int[]** hoặc API kiểu nguyên thủy như **IntStream** có thể phù hợp hơn, nhưng hãy chọn theo nhu cầu API và đo hiệu năng khi cần tối ưu.

### 6.2. Null trong nguồn và null ở chính nguồn

Cần phân biệt phần tử null với tham chiếu nguồn null:

- Mảng tham chiếu có thể chứa phần tử null. Vòng lặp vẫn đi đến vị trí đó và gán null cho biến vòng lặp nếu kiểu biến tương thích.
- Một **Iterable** có thể cung cấp phần tử null nếu implementation cho phép.
- Nếu chính biểu thức mảng là null, vòng lặp sẽ ném **NullPointerException** khi cần đọc độ dài mảng.
- Nếu chính biểu thức **Iterable** là null, lời gọi **iterator()** sẽ gây **NullPointerException**.
- Nếu phần tử **Integer** là null nhưng biến vòng lặp có kiểu **int**, thao tác unboxing gây **NullPointerException**.

Ví dụ:

~~~java
Integer[] values = {1, null, 3};

for (Integer value : values) {
    System.out.println(value); // Hợp lệ, có thể in null
}

for (int value : values) {
    System.out.println(value); // Ném NullPointerException tại phần tử null
}
~~~

## 7. Hiệu năng và lựa chọn kiểu đầu vào cho API

Với mảng, vòng **for-each** được diễn giải thành truy cập theo chỉ số, không cần tạo iterator. Với **Iterable**, nó gọi **iterator()** và sử dụng các thao tác của iterator. Nhiều implementation tạo một đối tượng iterator nhỏ cho mỗi lượt duyệt; JVM có thể tối ưu một số cấp phát tùy tình huống, nhưng không nên coi tối ưu đó là bảo đảm của API.

Thông thường cả hai cách duyệt đều có chi phí O(n) cho n phần tử nếu thao tác lấy phần tử tiếp theo là O(1). Tuy nhiên, với một iterator tùy biến, **next()** có thể thực hiện I/O, tính toán lười hoặc truy vấn dữ liệu, nên tổng chi phí còn phụ thuộc nguồn.

| Nhu cầu API | Kiểu đầu vào nên cân nhắc |
|---|---|
| Chỉ nhận dữ liệu mảng và cần truy cập chỉ số | **T[]** hoặc kiểu mảng cụ thể |
| Chỉ cần đọc tuần tự, không cần sửa collection | **Iterable<T>** |
| Cần điều khiển một lượt duyệt đã bắt đầu | **Iterator<T>** |
| Cần truy cập chỉ số, thay thế hoặc chèn trong danh sách | **List<T>** hoặc **ListIterator<T>** tùy thao tác |
| Cần xử lý dữ liệu số nguyên thủy lớn | Mảng nguyên thủy hoặc API chuyên kiểu nguyên thủy như **IntStream** |

Nếu API chỉ cần đọc tuần tự, nhận **Iterable<T>** thường linh hoạt hơn nhận **List<T>**, vì caller có thể truyền nhiều loại nguồn khác nhau mà không cần lộ cấu trúc lưu trữ. Nếu API cần truy cập ngẫu nhiên hoặc chỉnh sửa theo chỉ số, **Iterable<T>** không đủ; hãy công bố hợp đồng mạnh hơn phù hợp với nhu cầu.

Một **Iterator<T>** không tự triển khai **Iterable<T>**. Vì vậy, không thể viết **for-each** trực tiếp trên một iterator. Nếu API đang có iterator và cần một nguồn cho **for-each**, hãy thiết kế một wrapper **Iterable** với quy tắc rõ ràng về việc mỗi lần gọi **iterator()** trả về iterator mới hay trả lại cùng iterator một lần.

## 8. Kiểm thử sự khác nhau giữa hai dạng for-each

Kiểm thử nên xác minh dữ liệu và hành vi công khai, tránh phụ thuộc vào chi tiết bytecode của compiler.

### 8.1. Hai nguồn cho cùng kết quả khi thứ tự giống nhau

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.ArrayList;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ForEachArrayAndIterableTest {
    @Test
    void arrayAndIterableCanProduceSameValues() {
        String[] array = {"An", "Binh", "Chi"};
        Iterable<String> source = Arrays.asList("An", "Binh", "Chi");

        List<String> fromArray = new ArrayList<>();
        List<String> fromIterable = new ArrayList<>();

        for (String value : array) {
            fromArray.add(value);
        }
        for (String value : source) {
            fromIterable.add(value);
        }

        assertEquals(fromArray, fromIterable);
    }
}
~~~

### 8.2. Gán biến vòng lặp không thay đổi phần tử mảng

~~~java
@Test
void assigningLoopVariableDoesNotWriteBackToArray() {
    int[] values = {1, 2, 3};

    for (int value : values) {
        value = 0;
    }

    assertArrayEquals(new int[] {1, 2, 3}, values);
}
~~~

### 8.3. Thay đổi phần tử chưa được duyệt có thể được nhìn thấy

~~~java
@Test
void arrayLoopReadsCurrentValueAtEachIndex() {
    int[] values = {10, 20, 30};
    List<Integer> visited = new ArrayList<>();

    for (int value : values) {
        if (value == 10) {
            values[2] = 99;
        }
        visited.add(value);
    }

    assertEquals(Arrays.asList(10, 20, 99), visited);
}
~~~

Các phương thức 8.2 và 8.3 được đặt trong cùng lớp **ForEachArrayAndIterableTest** ở mục 8.1.

### 8.4. Kiểm tra phần tử null và unboxing

Đặt phương thức này cũng trong lớp **ForEachArrayAndIterableTest**; các import ở mục 8.1 đã đủ.

~~~java
@Test
void wrapperVariableCanReceiveNullButPrimitiveCannot() {
    Integer[] values = {1, null, 3};
    List<Integer> observed = new ArrayList<>();

    for (Integer value : values) {
        observed.add(value);
    }

    assertEquals(Arrays.asList(1, null, 3), observed);
    assertThrows(NullPointerException.class, () -> {
        for (int value : values) {
            // Unboxing phần tử null gây lỗi.
        }
    });
}
~~~

## 9. Ghi nhớ khi sử dụng for-each

- Cú pháp **for-each** trên mảng dùng chỉ số; trên **Iterable** dùng iterator.
- Mảng không triển khai **Iterable**, dù có thể duyệt mảng bằng cùng cú pháp.
- Thứ tự mảng theo chỉ số; thứ tự **Iterable** do iterator và hợp đồng nguồn dữ liệu quyết định.
- Gán lại biến vòng lặp không thay thế phần tử trong mảng hoặc collection.
- Cách thay đổi nguồn trong lúc duyệt phụ thuộc vào mảng, collection và iterator cụ thể.
- Mỗi lượt **for-each** trên **Iterable** gọi **iterator()**; khả năng duyệt lại phụ thuộc nguồn.
- Nếu API chỉ cần đọc tuần tự, **Iterable<T>** là một hợp đồng linh hoạt; nếu cần chỉ số hoặc chỉnh sửa, hãy chọn kiểu cụ thể hơn.

Phân biệt đúng hai cơ chế giúp ta chọn API phù hợp và tránh giả định sai về trạng thái duyệt. **for-each** làm cú pháp đọc tuần tự nhất quán, còn mảng và **Iterable** vẫn giữ những hợp đồng riêng về dữ liệu, thứ tự, thay đổi và vòng đời của từng lượt duyệt.
