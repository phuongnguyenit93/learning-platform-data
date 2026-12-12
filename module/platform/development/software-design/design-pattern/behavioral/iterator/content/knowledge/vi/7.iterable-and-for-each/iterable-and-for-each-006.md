# Duyệt lồng nhau mà các con trỏ không ảnh hưởng lẫn nhau

## Mục tiêu bài học

Khi dùng vòng lặp for-each trên một đối tượng **Iterable<T>**, Java lấy một **Iterator<T>** để thực hiện lượt duyệt. Nếu lồng hai vòng lặp trên cùng một tập hợp, mỗi vòng cần có trạng thái duyệt riêng. Nếu hai vòng dùng chung một iterator hoặc các iterator cùng sửa một con trỏ lưu trong tập hợp, vòng trong có thể làm vòng ngoài bỏ sót phần tử hoặc kết thúc sớm.

Mẫu Iterator giúp mã sử dụng duyệt tuần tự các phần tử mà không cần biết cấu trúc lưu trữ bên trong. Để hỗ trợ duyệt lồng nhau, một tập hợp có thể duyệt lại cần tạo iterator mới cho từng lượt duyệt; mỗi iterator giữ cursor riêng, còn tập hợp quản lý dữ liệu chung.

Sau bài này, bạn có thể:

- Giải thích cách for-each lấy iterator từ Iterable.
- Phân biệt trạng thái của tập hợp với trạng thái của từng iterator.
- Viết vòng lặp lồng nhau trên cùng một Iterable mà không làm các cursor can thiệp lẫn nhau.
- Nhận diện lỗi khi tái sử dụng một iterator hoặc đặt cursor dùng chung trong tập hợp.
- Kiểm thử nhiều iterator hoạt động xen kẽ và các trường hợp biên.
- Hiểu giới hạn khi collection thay đổi trong lúc nhiều lượt duyệt đang hoạt động.

Các ví dụ dùng Java 11 trở lên. Phần kiểm thử sử dụng JUnit 5.

## 1. Iterable và Iterator có trách nhiệm khác nhau

**Iterable<T>** đại diện cho một nguồn có thể cung cấp iterator. Giao diện này có phương thức **iterator()** để lấy một lượt duyệt.

**Iterator<T>** đại diện cho một lượt duyệt cụ thể. Nó giữ trạng thái như vị trí hiện tại, nút tiếp theo hoặc phần tử đang chờ. Những trạng thái này thuộc về đối tượng iterator, không nên dùng chung cho mọi lượt duyệt của tập hợp.

Có thể hình dung:

~~~text
Iterable / tập hợp
    |
    +-- iterator() --> Iterator A: cursor A
    |
    +-- iterator() --> Iterator B: cursor B
    |
    +-- iterator() --> Iterator C: cursor C

Dữ liệu nguồn được chia sẻ.
Trạng thái tiến của từng lượt duyệt độc lập.
~~~

Với một cấu trúc dữ liệu có thể duyệt lại, mỗi lần gọi **iterator()** nên tạo một iterator mới bắt đầu ở vị trí đầu tiên theo hợp đồng của tập hợp. Nhờ vậy, hai iterator có thể duyệt cùng nguồn dữ liệu ở các thời điểm và tốc độ khác nhau.

Ví dụ với một danh sách có sẵn:

~~~java
List<String> names = List.of("An", "Bình", "Chi");

Iterator<String> first = names.iterator();
Iterator<String> second = names.iterator();

System.out.println(first.next());  // An
System.out.println(second.next()); // An
System.out.println(first.next());  // Bình
System.out.println(second.next()); // Bình
~~~

Hai iterator đều bắt đầu từ phần tử đầu tiên. Gọi **next()** trên iterator thứ nhất không làm thay đổi vị trí của iterator thứ hai.

Cần phân biệt điều này với một nguồn chỉ dùng được một lần. Giao diện Iterable không tự biến một nguồn một lần thành nguồn có thể duyệt lại. Nếu một lớp đại diện cho luồng dữ liệu chỉ tiêu thụ một lần, nó cần mô tả rõ giới hạn đó; không nên giả định rằng mọi lời gọi **iterator()** đều có thể bắt đầu lại từ đầu.

## 2. For-each hoạt động thế nào?

Với một đối tượng triển khai **Iterable<T>**, vòng lặp for-each sử dụng iterator ở bên dưới.

Ví dụ:

~~~java
for (String name : names) {
    System.out.println(name);
}
~~~

Có thể hiểu tương đương về cơ chế với:

~~~java
Iterator<String> iterator = names.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();
    System.out.println(name);
}
~~~

Java gọi **iterator()** một lần khi bắt đầu vòng for-each đó. Iterator được tạo ra giữ trạng thái cho tới khi vòng lặp kết thúc.

Với mảng, for-each được triển khai dựa trên chỉ số mảng, không gọi **iterator()**. Vì vậy, khi giải thích hành vi iterator trong bài này, hãy tập trung vào đối tượng **Iterable**, chẳng hạn **List** hoặc tập hợp tùy chỉnh triển khai giao diện đó.

## 3. Vì sao vòng lặp lồng nhau cần hai iterator?

Xét yêu cầu tạo mọi cặp có thứ tự từ một tập hợp gồm ba số:

~~~java
List<Integer> numbers = List.of(1, 2, 3);

for (Integer left : numbers) {
    for (Integer right : numbers) {
        System.out.println("(" + left + ", " + right + ")");
    }
}
~~~

Vòng ngoài duyệt lần lượt **1**, **2**, **3**. Với mỗi giá trị của vòng ngoài, vòng trong phải bắt đầu lại từ **1** và duyệt hết **1**, **2**, **3**.

Kết quả có chín cặp:

~~~text
(1, 1)  (1, 2)  (1, 3)
(2, 1)  (2, 2)  (2, 3)
(3, 1)  (3, 2)  (3, 3)
~~~

Cơ chế thực hiện:

1. Vòng ngoài gọi **numbers.iterator()** và giữ iterator A.
2. Khi vòng ngoài nhận phần tử đầu tiên, vòng trong gọi **numbers.iterator()** và nhận iterator B.
3. Iterator B duyệt hết nguồn rồi kết thúc.
4. Vòng ngoài tiếp tục với iterator A.
5. Ở lần lặp ngoài tiếp theo, vòng trong gọi **iterator()** lần nữa và nhận một iterator mới C.

Như vậy, vòng trong có một cursor riêng ở mỗi lượt chạy. Việc nó đi tới cuối nguồn không làm cursor của vòng ngoài thay đổi.

Với n phần tử, ví dụ tạo n² cặp. Độ phức tạp thời gian là **O(n²)** nếu mỗi lượt duyệt một phần tử có chi phí O(1). Nếu cấu trúc dữ liệu có chi phí lấy phần tử hoặc tạo iterator khác, cần tính thêm chi phí tương ứng.

## 4. Cài đặt Iterable tùy chỉnh với cursor riêng

Để thấy rõ cơ chế, hãy xây dựng một dãy số nguyên dùng mảng. Lớp dãy giữ dữ liệu; mỗi đối tượng iterator có chỉ số riêng.

~~~java
import java.util.Iterator;
import java.util.NoSuchElementException;

public final class IntSequence implements Iterable<Integer> {
    private final int[] values;

    public IntSequence(int... values) {
        this.values = values.clone();
    }

    @Override
    public Iterator<Integer> iterator() {
        return new Cursor();
    }

    private final class Cursor implements Iterator<Integer> {
        private int index;

        @Override
        public boolean hasNext() {
            return index < values.length;
        }

        @Override
        public Integer next() {
            if (!hasNext()) {
                throw new NoSuchElementException();
            }

            return values[index++];
        }
    }
}
~~~

Điểm quan trọng là **index** được khai báo bên trong lớp **Cursor**. Mỗi lần gọi **iterator()**, biểu thức **new Cursor()** tạo một đối tượng mới, do đó mỗi lượt duyệt bắt đầu với **index = 0**.

Dùng cùng một đối tượng IntSequence trong hai vòng lặp:

~~~java
IntSequence sequence = new IntSequence(1, 2, 3);

for (Integer left : sequence) {
    for (Integer right : sequence) {
        System.out.println("(" + left + ", " + right + ")");
    }
}
~~~

Vòng lặp tạo đủ chín cặp như ví dụ với List. Lớp **IntSequence** không cần biết có bao nhiêu vòng lặp đang hoạt động; nó chỉ cung cấp một iterator mới khi được yêu cầu.

### Trạng thái được đặt ở đâu?

| Thành phần | Trạng thái nên sở hữu |
|---|---|
| IntSequence | Mảng dữ liệu và thông tin mô tả nguồn |
| Cursor A | Chỉ số của lượt duyệt A |
| Cursor B | Chỉ số của lượt duyệt B |
| Vòng lặp ngoài | Giá trị phần tử hiện tại do iterator A trả về |
| Vòng lặp trong | Giá trị phần tử hiện tại do iterator B trả về |

Không đặt **index** duyệt trong **IntSequence** nếu muốn hỗ trợ nhiều lượt duyệt độc lập. Nếu index thuộc tập hợp, iterator A và iterator B sẽ cùng đọc và thay đổi một biến, làm sai thứ tự và số phần tử được duyệt.

## 5. Lỗi khi dùng chung một iterator

Một lỗi khác là tạo iterator một lần rồi dùng nó cho cả vòng ngoài và vòng trong:

~~~java
Iterator<Integer> cursor = sequence.iterator();

while (cursor.hasNext()) {
    Integer left = cursor.next();

    while (cursor.hasNext()) {
        Integer right = cursor.next();
        System.out.println("(" + left + ", " + right + ")");
    }
}
~~~

Vòng trong và vòng ngoài cùng gọi **next()** trên một đối tượng **cursor**. Vòng trong tiêu thụ các phần tử còn lại. Khi quay lại vòng ngoài, iterator đã hết nên vòng ngoài không thể tiếp tục.

Vấn đề không nằm ở cú pháp while hay for-each. Vấn đề là hai công việc độc lập đang chia sẻ cùng một trạng thái duyệt.

Cách sửa là tạo iterator trong phạm vi của từng lượt duyệt bên trong:

~~~java
Iterator<Integer> outer = sequence.iterator();

while (outer.hasNext()) {
    Integer left = outer.next();

    Iterator<Integer> inner = sequence.iterator();

    while (inner.hasNext()) {
        Integer right = inner.next();
        System.out.println("(" + left + ", " + right + ")");
    }
}
~~~

Mỗi vòng có một đối tượng iterator riêng. Sau khi vòng trong kết thúc, iterator của vòng ngoài vẫn giữ nguyên vị trí của nó.

Nếu dùng for-each, Java thực hiện việc tạo iterator cho từng vòng giúp mã ngắn gọn và dễ đọc hơn.

## 6. Lỗi khi cursor được đặt trong tập hợp

Ngay cả khi phương thức **iterator()** tạo đối tượng iterator mới, việc đặt cursor trong tập hợp vẫn khiến các iterator can thiệp lẫn nhau.

Ví dụ sai:

~~~java
public final class BrokenSequence implements Iterable<Integer> {
    private final int[] values;
    private int sharedIndex;

    public BrokenSequence(int... values) {
        this.values = values.clone();
    }

    @Override
    public Iterator<Integer> iterator() {
        return new Iterator<Integer>() {
            @Override
            public boolean hasNext() {
                return sharedIndex < values.length;
            }

            @Override
            public Integer next() {
                if (!hasNext()) {
                    throw new NoSuchElementException();
                }

                return values[sharedIndex++];
            }
        };
    }
}
~~~

Mặc dù mỗi lần gọi **iterator()** tạo một đối tượng iterator ẩn danh mới, tất cả chúng đều truy cập trường **sharedIndex** của cùng một đối tượng BrokenSequence.

Ví dụ:

~~~java
BrokenSequence sequence = new BrokenSequence(1, 2, 3);

Iterator<Integer> first = sequence.iterator();
Iterator<Integer> second = sequence.iterator();

System.out.println(first.next());  // 1
System.out.println(second.next()); // 2, không phải 1
~~~

Iterator thứ hai bắt đầu từ vị trí 2 vì iterator thứ nhất đã tăng **sharedIndex**. Đây là dấu hiệu cho thấy trạng thái duyệt đang nằm sai chỗ.

Sửa thiết kế bằng cách chuyển chỉ số vào từng iterator:

~~~java
@Override
public Iterator<Integer> iterator() {
    return new Iterator<Integer>() {
        private int index;

        @Override
        public boolean hasNext() {
            return index < values.length;
        }

        @Override
        public Integer next() {
            if (!hasNext()) {
                throw new NoSuchElementException();
            }

            return values[index++];
        }
    };
}
~~~

Trường **index** ở đây thuộc đối tượng iterator ẩn danh mới tạo, nên mỗi lượt duyệt có trạng thái riêng.

## 7. Duyệt lồng nhau bằng iterator tường minh

For-each thường là lựa chọn dễ đọc nhất. Tuy nhiên, khi cần kiểm soát chính xác thời điểm tạo iterator, có thể viết tường minh:

~~~java
Iterator<Integer> outer = sequence.iterator();

while (outer.hasNext()) {
    Integer left = outer.next();

    Iterator<Integer> inner = sequence.iterator();
    while (inner.hasNext()) {
        Integer right = inner.next();

        System.out.println("(" + left + ", " + right + ")");
    }
}
~~~

Cách viết này làm rõ rằng iterator trong được tạo lại cho từng phần tử của vòng ngoài.

Không nên tạo iterator trong một biến duy nhất bên ngoài vòng ngoài rồi tái sử dụng:

~~~java
Iterator<Integer> outer = sequence.iterator();
Iterator<Integer> inner = sequence.iterator();

while (outer.hasNext()) {
    Integer left = outer.next();

    while (inner.hasNext()) {
        System.out.println("(" + left + ", " + inner.next() + ")");
    }
}
~~~

Trong đoạn mã trên, iterator trong chỉ duyệt được một lần. Từ vòng ngoài thứ hai trở đi, nó đã ở trạng thái kết thúc. Nếu yêu cầu là ghép mỗi phần tử ngoài với toàn bộ phần tử trong, phải tạo iterator trong mới ở mỗi lượt ngoài.

## 8. Duyệt lồng nhau và thay đổi collection

Hai iterator độc lập về trạng thái không có nghĩa là dữ liệu nguồn được nhân đôi. Cả hai thường cùng tham chiếu tới một tập hợp.

Nếu collection bị thay đổi cấu trúc trong khi cả hai iterator đang hoạt động, hành vi phụ thuộc vào hợp đồng của collection và iterator. Với các iterator fail-fast thông thường, sửa đổi cấu trúc từ bên ngoài iterator có thể khiến một hoặc cả hai iterator ném **ConcurrentModificationException** ở lần kiểm tra tiếp theo.

Ví dụ tình huống cần tránh:

~~~java
List<Integer> numbers = new ArrayList<>(List.of(1, 2, 3));

for (Integer left : numbers) {
    for (Integer right : numbers) {
        if (right == 2) {
            numbers.add(4);
        }
    }
}
~~~

Vòng trong thay đổi cấu trúc danh sách khi các iterator đang duyệt. Iterator có thể phát hiện sửa đổi và ném **ConcurrentModificationException**. Không nên dựa vào thời điểm ngoại lệ xuất hiện để điều phối logic chương trình.

Nếu cần thay đổi dữ liệu khi duyệt lồng nhau, hãy chọn chính sách rõ ràng:

- Tạo bản sao hoặc snapshot để duyệt trên dữ liệu ổn định.
- Thu thập các thay đổi cần thực hiện rồi áp dụng sau khi các lượt duyệt kết thúc.
- Dùng API chuyên dụng của collection nếu API đó hỗ trợ thao tác mong muốn.
- Nếu sử dụng collection đồng thời, đọc hợp đồng về iterator của collection đó. Tính độc lập của cursor không tự làm dữ liệu an toàn khi truy cập nhiều luồng.

Lưu ý rằng **ConcurrentModificationException** liên quan đến thay đổi cấu trúc nguồn, còn việc vòng lặp lồng nhau dùng chung một iterator là lỗi chia sẻ trạng thái duyệt. Đây là hai vấn đề khác nhau.

## 9. Kiểm thử nhiều iterator độc lập

Một tập hợp có thể duyệt lại nên được kiểm thử với hai iterator trên cùng nguồn. Hãy kiểm tra việc tạo iterator mới, gọi xen kẽ và duyệt lồng nhau.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.util.Iterator;
import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class IntSequenceTest {

    @Test
    void eachIteratorStartsAtTheBeginning() {
        IntSequence sequence = new IntSequence(10, 20, 30);

        Iterator<Integer> first = sequence.iterator();
        Iterator<Integer> second = sequence.iterator();

        assertNotSame(first, second);
        assertEquals(10, first.next());
        assertEquals(10, second.next());
        assertEquals(20, first.next());
        assertEquals(20, second.next());
    }

    @Test
    void nestedForEachUsesIndependentCursors() {
        IntSequence sequence = new IntSequence(1, 2, 3);

        int pairCount = 0;

        for (Integer left : sequence) {
            for (Integer right : sequence) {
                pairCount++;
            }
        }

        assertEquals(9, pairCount);
    }

    @Test
    void repeatedHasNextDoesNotAdvanceEitherIterator() {
        IntSequence sequence = new IntSequence(4, 5);

        Iterator<Integer> first = sequence.iterator();
        Iterator<Integer> second = sequence.iterator();

        assertTrue(first.hasNext());
        assertTrue(first.hasNext());
        assertTrue(second.hasNext());

        assertEquals(4, first.next());
        assertEquals(4, second.next());
    }

    @Test
    void emptySequenceCreatesIndependentEmptyIterators() {
        IntSequence sequence = new IntSequence();

        Iterator<Integer> first = sequence.iterator();
        Iterator<Integer> second = sequence.iterator();

        assertFalse(first.hasNext());
        assertFalse(second.hasNext());
        assertThrows(NoSuchElementException.class, first::next);
        assertThrows(NoSuchElementException.class, second::next);
    }

    @Test
    void eachInnerTraversalRestartsFromTheBeginning() {
        IntSequence sequence = new IntSequence(7, 8);
        StringBuilder result = new StringBuilder();

        for (Integer outer : sequence) {
            for (Integer inner : sequence) {
                result.append(outer).append(inner).append(" ");
            }
        }

        assertEquals("77 78 87 88 ", result.toString());
    }
}
~~~

Các kiểm thử xác nhận:

- Hai lần gọi **iterator()** tạo hai đối tượng iterator riêng.
- Mỗi iterator bắt đầu từ phần tử đầu.
- Tiến độ của iterator thứ nhất không làm thay đổi tiến độ của iterator thứ hai.
- For-each lồng nhau tạo đủ số cặp mong đợi.
- Gọi **hasNext()** nhiều lần không làm tiêu thụ phần tử.
- Nguồn rỗng vẫn tạo các lượt duyệt rỗng độc lập.

Trong dự án thực tế, nên bổ sung kiểm thử với nguồn có thể thay đổi, chính sách fail-fast và iterator một lần nếu ứng dụng có hỗ trợ loại nguồn đó.

## 10. Checklist khi thiết kế Iterable cho duyệt lồng nhau

1. **iterator()** có tạo iterator mới cho mỗi lượt duyệt được hỗ trợ không?
2. Cursor có thuộc về từng iterator thay vì thuộc về tập hợp không?
3. Hai iterator có thể được gọi xen kẽ mà không ảnh hưởng vị trí của nhau không?
4. Vòng lặp trong có tạo iterator mới cho mỗi lần chạy ngoài không?
5. Có vô tình dùng cùng một đối tượng iterator cho cả hai vòng không?
6. Nguồn dữ liệu có thực sự hỗ trợ duyệt lại không, hay chỉ tiêu thụ một lần?
7. Hành vi khi collection bị sửa đổi trong lúc duyệt đã được xác định chưa?
8. Đã kiểm thử tập hợp rỗng, một phần tử, nhiều phần tử và hai iterator hoạt động xen kẽ chưa?
9. Đã phân biệt lỗi chia sẻ cursor với lỗi sửa đổi cấu trúc collection chưa?
10. Độ phức tạp của vòng lặp lồng nhau có phù hợp với kích thước dữ liệu không?

## Tự đánh giá

1. **Iterable<T>** và **Iterator<T>** khác nhau ở trách nhiệm nào?
2. Vì sao hai vòng for-each trên cùng một Iterable có thể duyệt độc lập?
3. Trong một vòng lặp lồng nhau, khi nào iterator trong được tạo?
4. Vì sao không nên lưu cursor dùng chung trong lớp tập hợp?
5. Điều gì xảy ra nếu vòng trong và vòng ngoài cùng gọi next() trên một iterator?
6. Một Iterable có luôn bảo đảm mọi iterator() đều có thể bắt đầu lại từ đầu không?
7. Hai iterator độc lập về cursor có làm collection an toàn khi truy cập đồng thời không?
8. Vì sao thay đổi cấu trúc collection trong vòng trong có thể ảnh hưởng iterator ngoài?

**Gợi ý trả lời:** Iterable cung cấp iterator, còn Iterator quản lý trạng thái của một lượt duyệt. Với một tập hợp có thể duyệt lại, mỗi vòng for-each gọi iterator() để lấy iterator riêng. Vòng trong tạo iterator khi bắt đầu mỗi lượt chạy, nên nó bắt đầu lại từ đầu nếu nguồn hỗ trợ duyệt lại. Cursor phải thuộc từng iterator để các lượt duyệt không chia sẻ tiến độ. Dùng chung một iterator khiến vòng trong tiêu thụ phần tử mà vòng ngoài cần. Iterable không tự biến nguồn một lần thành nguồn có thể lặp lại; cần xem hợp đồng của nguồn cụ thể. Cursor độc lập không đồng nghĩa dữ liệu an toàn đa luồng. Thay đổi cấu trúc có thể khiến iterator fail-fast phát hiện sửa đổi và ném ConcurrentModificationException.
