# PrimitiveIterator và chi phí boxing của phần tử nguyên thủy

Trong mẫu Iterator, mã sử dụng chỉ cần biết cách hỏi còn phần tử hay không và lấy phần tử kế tiếp. Cấu trúc lưu trữ có thể là mảng, danh sách, cây hoặc một nguồn dữ liệu được tính toán. Java cung cấp `Iterator<E>` cho phần lớn kiểu dữ liệu, nhưng giao diện generic này làm việc với kiểu tham chiếu. Khi duyệt dữ liệu số nguyên thủy như `int`, `long` hoặc `double`, việc chuyển qua các wrapper `Integer`, `Long` hoặc `Double` có thể tạo thêm thao tác boxing và unboxing.

`PrimitiveIterator` là biến thể của Iterator dành cho ba kiểu nguyên thủy mà Java Streams hỗ trợ chuyên biệt: `int`, `long` và `double`. Nó giữ nguyên ý tưởng đóng gói cách duyệt của Iterator, đồng thời cung cấp phương thức trả về giá trị nguyên thủy để tránh boxing trên đường duyệt. Lựa chọn này hữu ích khi dữ liệu lớn hoặc vòng lặp nằm trên đường chạy nóng, nhưng chỉ có tác dụng nếu cả nguồn dữ liệu và cách gọi API đều giữ được kiểu nguyên thủy.

## Vì sao Iterator generic có thể phát sinh boxing?

Java không cho phép dùng kiểu nguyên thủy làm tham số kiểu generic. Vì vậy, `Iterator<int>` không hợp lệ; kiểu tương ứng thường là `Iterator<Integer>`:

```java
Iterator<Integer> iterator = numbers.iterator();
while (iterator.hasNext()) {
    int value = iterator.next();
    process(value);
}
```

`next()` trả về một `Integer`. Khi gán kết quả cho biến `int`, Java thực hiện unboxing để lấy giá trị nguyên thủy. Nếu trước đó một giá trị `int` được đưa vào cấu trúc generic như `List<Integer>`, Java thực hiện boxing để tạo hoặc lấy một wrapper `Integer`. Boxing và unboxing được trình biên dịch hỗ trợ tự động, nên mã nguồn có thể trông giống như đang làm việc hoàn toàn với `int` dù API thực tế đang truyền các đối tượng wrapper.

Cần phân biệt hai tình huống:

- Với `List<Integer>`, các phần tử đã được lưu dưới dạng tham chiếu `Integer`. `Iterator.next()` thường chỉ trả lại tham chiếu đang có; thao tác unboxing xuất hiện khi chương trình cần một `int`. Chi phí boxing thường đã xảy ra lúc đưa giá trị nguyên thủy vào danh sách.
- Với nguồn dữ liệu nguyên thủy như `int[]`, nếu chuyển thành `Stream<Integer>` bằng `boxed()`, mỗi phần tử được biểu diễn qua kiểu wrapper ở ranh giới API đó. Việc duyệt tiếp bằng `Iterator<Integer>` có thể mang theo chi phí boxing và unboxing.

Boxing không đồng nghĩa chắc chắn mỗi lần đều cấp phát một đối tượng mới. Java có cơ chế lưu đệm wrapper cho một số giá trị, và JIT có thể tối ưu một số cấp phát trong ngữ cảnh phù hợp. Tuy nhiên, mã vẫn phải tuân theo ngữ nghĩa kiểu tham chiếu; không nên dựa vào lưu đệm hoặc tối ưu của JVM để thiết kế đường xử lý dữ liệu lớn.

## PrimitiveIterator trong Java

`java.util.PrimitiveIterator<T, T_CONS>` mở rộng `Iterator<T>`. Các giao diện con chuyên biệt là:

| Giao diện | Phương thức lấy phần tử nguyên thủy | Kiểu callback chuyên biệt |
|---|---|---|
| `PrimitiveIterator.OfInt` | `nextInt()` | `IntConsumer` |
| `PrimitiveIterator.OfLong` | `nextLong()` | `LongConsumer` |
| `PrimitiveIterator.OfDouble` | `nextDouble()` | `DoubleConsumer` |

Mỗi giao diện con vẫn là một `Iterator` của wrapper tương ứng: `OfInt` cũng là `Iterator<Integer>`, `OfLong` là `Iterator<Long>`, và `OfDouble` là `Iterator<Double>`. Chúng bổ sung phương thức lấy giá trị nguyên thủy. Ví dụ, `OfInt.nextInt()` trả về `int`; phương thức `next()` kế thừa có thể được dùng khi cần `Integer`, nhưng khi gọi nó, giá trị nguyên thủy phải được boxing thành wrapper.

Vì thế, biến có kiểu `PrimitiveIterator.OfInt` chưa đủ để bảo đảm đường duyệt không boxing. Hãy gọi `nextInt()` thay vì `next()` nếu mục tiêu là giữ dữ liệu ở dạng `int`.

### Tự cài đặt một iterator cho mảng int

Ví dụ dưới đây bọc một mảng `int` và giữ vị trí hiện tại bên trong iterator. Mã sử dụng không cần biết dữ liệu được lưu trong mảng hay cách chỉ số được quản lý:

```java
import java.util.NoSuchElementException;
import java.util.Objects;
import java.util.PrimitiveIterator;

static PrimitiveIterator.OfInt iteratorOf(int[] values) {
    Objects.requireNonNull(values, "values");

    return new PrimitiveIterator.OfInt() {
        private int index;

        @Override
        public boolean hasNext() {
            return index < values.length;
        }

        @Override
        public int nextInt() {
            if (!hasNext()) {
                throw new NoSuchElementException();
            }
            return values[index++];
        }
    };
}
```

Cách sử dụng giữ giá trị ở kiểu `int` trong toàn bộ vòng lặp:

```java
int[] scores = {12, 18, 25, 31};
PrimitiveIterator.OfInt iterator = iteratorOf(scores);

while (iterator.hasNext()) {
    int score = iterator.nextInt();
    System.out.println(score * 2);
}
```

Iterator chỉ lưu tham chiếu đến mảng và một chỉ số, không tạo danh sách wrapper cho các phần tử. Ví dụ này không sao chép mảng: nếu mã khác sửa một phần tử trước khi iterator đọc đến vị trí đó, iterator sẽ thấy giá trị mới. Nếu yêu cầu của ứng dụng là duyệt một ảnh chụp dữ liệu ổn định, factory có thể sao chép mảng trước khi tạo iterator; quyết định đó thuộc về hợp đồng của nguồn dữ liệu.

`nextInt()` phải ném `NoSuchElementException` khi iterator đã hết phần tử, tương tự yêu cầu của `Iterator.next()`. `hasNext()` chỉ kiểm tra trạng thái, không tiêu thụ phần tử. Việc không hỗ trợ xóa là hợp lệ; mặc định `Iterator.remove()` ném `UnsupportedOperationException`. Nếu một iterator có hỗ trợ xóa, nó phải định nghĩa rõ tác động lên nguồn và trạng thái duyệt.

## Dùng iterator nguyên thủy từ Java Streams

Java cung cấp `IntStream`, `LongStream` và `DoubleStream` để xử lý dữ liệu nguyên thủy. Phương thức `iterator()` của mỗi stream trả về giao diện iterator chuyên biệt tương ứng:

```java
import java.util.Arrays;
import java.util.PrimitiveIterator;

int[] values = {4, 7, 10};
PrimitiveIterator.OfInt iterator = Arrays.stream(values).iterator();

while (iterator.hasNext()) {
    int value = iterator.nextInt();
    System.out.println(value + 1);
}
```

`Arrays.stream(int[])` tạo `IntStream`, do đó iterator nhận được là `PrimitiveIterator.OfInt`. Đường duyệt này không cần chuyển từng phần tử thành `Integer`. Tương tự, `Arrays.stream(longArray).iterator()` trả về `OfLong`, còn stream từ `double[]` trả về `OfDouble`.

Nếu bài toán chỉ cần lọc, biến đổi hoặc tổng hợp dữ liệu, có thể giữ nguyên pipeline nguyên thủy và không lấy iterator thủ công:

```java
int total = Arrays.stream(values)
        .filter(value -> value > 5)
        .map(value -> value * 2)
        .sum();
```

Các thao tác của `IntStream` dùng kiểu hàm chuyên biệt như `IntPredicate`, `IntUnaryOperator` và `IntConsumer`. Khi cần chuyển sang API generic, `boxed()` tạo `Stream<Integer>`:

```java
Iterator<Integer> boxedIterator = Arrays.stream(values)
        .boxed()
        .iterator();
```

Đây là ranh giới chuyển từ luồng nguyên thủy sang luồng wrapper. Hãy trì hoãn `boxed()` đến khi thật sự cần API nhận đối tượng `Integer`, chẳng hạn khi tích hợp với một thư viện generic.

### Lưu ý với Iterable và vòng lặp for-each

`Iterable<Integer>.iterator()` có kiểu trả về `Iterator<Integer>`. Một phương thức triển khai vẫn có thể trả về `PrimitiveIterator.OfInt` vì `OfInt` là kiểu con của `Iterator<Integer>`, nhưng vòng lặp for-each trên `Iterable<Integer>` được biên dịch dựa trên `Iterator.next()`. Do đó, giá trị vẫn đi qua `Integer` rồi mới unbox khi gán vào biến `int`:

```java
Iterable<Integer> iterable = () -> iteratorOf(values);

for (int value : iterable) {
    process(value); // next() trả Integer, sau đó unbox thành int
}
```

Nếu cần đường duyệt nguyên thủy, hãy để API công khai kiểu `PrimitiveIterator.OfInt` hoặc `IntStream` và gọi `nextInt()`/các thao tác chuyên biệt trực tiếp. Kiểu trả về `Iterable<Integer>` thuận tiện cho tính tương thích với API generic, nhưng không thể biểu đạt vòng lặp for-each lấy phần tử bằng `nextInt()`.

## Chọn API phù hợp với hợp đồng duyệt

| API | Hướng duyệt và kiểu phần tử | Khi nên dùng |
|---|---|---|
| `Iterator<E>` | Tuần tự, phần tử kiểu tham chiếu | Cấu trúc generic như `List<E>` hoặc API cần tương thích rộng |
| `ListIterator<E>` | Hai chiều trên danh sách, phần tử kiểu tham chiếu | Cần `previous()`, chỉ số hoặc cập nhật danh sách trong khi duyệt |
| `PrimitiveIterator.OfInt` / `OfLong` / `OfDouble` | Tuần tự, lấy trực tiếp giá trị nguyên thủy | Duyệt nguồn primitive mà không muốn boxing từng phần tử |
| `IntStream` / `LongStream` / `DoubleStream` | Pipeline xử lý kiểu nguyên thủy | Cần lọc, ánh xạ, tổng hợp hoặc xử lý song song theo pipeline |
| `Spliterator.OfInt` và các biến thể | Có thể chia nguồn thành các phần để duyệt | Cần mô hình duyệt có khả năng phân tách, thường dùng với Streams |

Java không cung cấp `PrimitiveListIterator` tương ứng cho danh sách hai chiều. `ListIterator<E>` vẫn làm việc với kiểu tham chiếu. Nếu ứng dụng cần duyệt hai chiều trên mảng nguyên thủy, có thể thiết kế giao diện riêng với các phương thức như `hasPrevious()` và `previousInt()`, đồng thời quy định rõ hành vi khi nguồn thay đổi. Không nên chọn `PrimitiveIterator` chỉ vì tên có chữ “Primitive”; hãy chọn theo hướng duyệt và hợp đồng mà người gọi cần.

Một nguồn `List<Integer>` cũng không tự trở thành vùng nhớ nguyên thủy khi được duyệt bằng `PrimitiveIterator.OfInt`. Nếu tự viết adapter trên danh sách đó, adapter phải đọc `Integer` rồi unbox sang `int`; nó có thể tránh boxing ở đầu ra, nhưng wrapper vẫn tồn tại trong cấu trúc lưu trữ. Muốn loại bỏ chi phí lưu trữ wrapper, cần thay đổi cách biểu diễn dữ liệu, chẳng hạn dùng `int[]` hoặc một cấu trúc primitive chuyên biệt.

## Đánh giá chi phí và hiệu năng

Lợi ích chính của iterator nguyên thủy là giữ giá trị ở dạng nguyên thủy qua ranh giới duyệt. Điều này có thể giảm số lần boxing, lượng wrapper tạm thời, áp lực lên bộ nhớ heap và công việc thu gom rác. Tuy vậy, iterator vẫn là một đối tượng; callback, pipeline, truy cập nguồn và các thao tác khác vẫn có chi phí. `PrimitiveIterator` không cam kết mọi chương trình sẽ chạy nhanh hơn.

Hiệu quả phụ thuộc vào kích thước dữ liệu, cách tạo nguồn, số lần lặp, hành vi của JIT và phần việc thực hiện bên trong vòng lặp. Với dữ liệu nhỏ hoặc công việc mỗi phần tử rất nặng, chênh lệch boxing có thể không đáng kể. Với một đường xử lý số học lớn và lặp lại thường xuyên, giữ dữ liệu ở dạng primitive có thể tạo khác biệt rõ hơn.

Khi cần xác nhận lợi ích, hãy đo hai cách triển khai thực hiện cùng một công việc trên cùng dữ liệu. Dùng JMH với warm-up, nhiều lần đo và fork phù hợp; trả về hoặc tiêu thụ kết quả để tránh phép tính bị loại bỏ. Có thể dùng profiler cấp phát như `-prof gc` để quan sát lượng cấp phát và hoạt động GC. Tránh kết luận từ một lần đo bằng `System.nanoTime()` vì kết quả dễ bị ảnh hưởng bởi JIT, trạng thái JVM và nhiễu của hệ thống.

## Kiểm thử các trường hợp biên

Khi tự cài đặt `PrimitiveIterator`, nên kiểm tra ít nhất các trường hợp sau:

1. **Nguồn rỗng:** `hasNext()` trả về `false` ngay từ đầu; gọi `nextInt()` phải ném `NoSuchElementException`.
2. **Một phần tử và nhiều phần tử:** mỗi giá trị được trả đúng một lần, đúng thứ tự; sau phần tử cuối, `hasNext()` trả về `false`.
3. **Gọi `hasNext()` lặp lại:** nhiều lần kiểm tra liên tiếp không làm mất hoặc bỏ qua phần tử.
4. **Duyệt hết bằng `forEachRemaining`:** callback nhận đúng các giá trị còn lại và iterator ở trạng thái hết phần tử sau đó.
5. **Nguồn không hợp lệ:** factory xử lý `null` theo hợp đồng đã công bố; ví dụ trên chủ động ném `NullPointerException` qua `Objects.requireNonNull`.
6. **Thay đổi nguồn:** xác minh iterator nhìn thấy thay đổi hay dùng bản sao, theo đúng hợp đồng mà implementation lựa chọn.

`PrimitiveIterator.OfInt` có overload `forEachRemaining(IntConsumer)`. Để thể hiện rõ callback nhận `int`, có thể viết lambda với kiểu tham số nguyên thủy:

```java
PrimitiveIterator.OfInt iterator = iteratorOf(values);
iterator.forEachRemaining((int value) -> process(value));
```

Nếu chuyển iterator sang kiểu `Iterator<Integer>` hoặc chọn overload nhận `Consumer<Integer>`, đường gọi sẽ làm việc với wrapper. Khi kiểm thử mục tiêu hiệu năng, hãy kiểm tra kiểu iterator và phương thức thực sự được gọi, thay vì chỉ nhìn kiểu biến cục bộ ở một đoạn mã.

## Kết luận

`PrimitiveIterator` mở rộng mẫu Iterator cho dữ liệu `int`, `long` và `double`: người gọi vẫn duyệt tuần tự qua một hợp đồng ổn định, còn implementation giữ cách biểu diễn nguyên thủy ở phương thức `nextInt()`, `nextLong()` hoặc `nextDouble()`. Để tránh boxing có ý nghĩa, hãy giữ kiểu primitive từ nguồn đến nơi xử lý, tránh gọi `next()` hoặc chuyển sớm sang `Stream<Integer>`, và đo hiệu năng trên workload thực tế. Khi cần API generic, `Iterator<E>` và `Iterable<E>` vẫn là lựa chọn phù hợp; khi cần dữ liệu primitive, dùng iterator hoặc stream chuyên biệt để làm rõ hợp đồng và chi phí của đường xử lý.
