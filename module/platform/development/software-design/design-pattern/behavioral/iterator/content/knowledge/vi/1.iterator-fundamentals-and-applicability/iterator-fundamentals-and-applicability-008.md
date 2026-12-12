# Nhận diện trường hợp vòng lặp trực tiếp đã đáp ứng nhu cầu

## Mục tiêu bài học

Mẫu Iterator giúp mã sử dụng duyệt lần lượt các phần tử mà không cần biết dữ liệu được lưu bằng mảng, danh sách liên kết, cây hay một cấu trúc khác. Tuy vậy, không phải đoạn duyệt nào cũng cần một iterator do ta tự thiết kế.

Sau bài này, bạn có thể:

- Nhận ra khi một vòng lặp đơn giản đã diễn đạt đúng yêu cầu.
- Phân biệt duyệt theo chỉ số với duyệt qua giao diện **Iterable**/**Iterator** của Java.
- Chọn cách duyệt phù hợp với kiểu dữ liệu, độ phức tạp và thao tác cần thực hiện.
- Nhận diện rủi ro khi collection thay đổi trong lúc duyệt và xác định các trường hợp biên cần kiểm thử.

Các ví dụ sử dụng API Java 11 trở lên, gồm `List.of()` và `String.isBlank()`. Khi ghép một đoạn mã vào lớp hoàn chỉnh, hãy bổ sung các import cần thiết từ `java.util`.

## 1. Bắt đầu từ yêu cầu, không bắt đầu từ tên mẫu thiết kế

Một vòng lặp trực tiếp thường phù hợp khi thuật toán đã biết rõ cấu trúc dữ liệu và cách truy cập phần tử. Ví dụ, với một mảng, chỉ số là một phần tự nhiên của dữ liệu:

~~~java
int[] scores = {8, 9, 7, 10};

int total = 0;
for (int i = 0; i < scores.length; i++) {
    total += scores[i];
}

System.out.println(total);
~~~

Đoạn mã này ngắn, dễ đọc và thể hiện rõ ý định: đi qua từng vị trí của mảng để cộng điểm. Việc tạo thêm một lớp iterator chỉ để che vòng lặp trên sẽ làm tăng số thành phần cần hiểu và bảo trì mà không đem lại lợi ích tương xứng.

Hãy phân biệt ba cách viết thường gặp:

- **Vòng lặp theo chỉ số** truy cập phần tử bằng vị trí, chẳng hạn **array[i]** hoặc **list.get(i)**.
- **Vòng lặp for-each trên mảng** vẫn duyệt mảng theo cơ chế chỉ số do Java quản lý.
- **Vòng lặp for-each trên đối tượng Iterable** sử dụng iterator do **iterator()** cung cấp. Cú pháp vòng lặp vẫn đơn giản, nhưng việc lấy phần tử được giao cho giao diện duyệt.

Ví dụ với một danh sách:

~~~java
List<String> names = List.of("An", "Bình", "Chi");

for (String name : names) {
    System.out.println(name);
}
~~~

Với **List**, cú pháp for-each dựa trên **Iterator**. Người viết mã không phải quản lý chỉ số hay gọi **hasNext()** và **next()** bằng tay. Đây là một ví dụ cho thấy ta có thể dùng cú pháp vòng lặp quen thuộc mà vẫn hưởng lợi từ giao diện duyệt đã có.

## 2. Khi nào vòng lặp trực tiếp là đủ?

Một vòng lặp đơn giản thường là lựa chọn hợp lý khi các điều kiện sau đúng:

1. **Cấu trúc dữ liệu đã rõ và ổn định trong phạm vi thuật toán.** Chẳng hạn, đầu vào là mảng hoặc một vùng dữ liệu có chỉ số được xác định rõ.
2. **Vị trí là một phần của yêu cầu.** Thuật toán cần so sánh phần tử hiện tại với phần tử liền trước, cập nhật theo chỉ số, xử lý từng cặp vị trí hoặc truy cập một vùng con.
3. **Chỉ có một cách duyệt đơn giản.** Không cần cung cấp nhiều chiến lược duyệt, nhiều con trỏ độc lập hay một thứ tự duyệt đặc biệt.
4. **Vòng lặp nằm gần nơi sử dụng dữ liệu.** Người đọc có thể hiểu điều kiện dừng, thứ tự truy cập và tác động của mỗi bước mà không phải lần theo nhiều lớp.
5. **Chi phí truy cập phù hợp.** Cách truy cập phần tử không làm thuật toán chậm đi ngoài dự kiến.

Ví dụ, thuật toán cần so sánh các phần tử kề nhau của một mảng thì chỉ số là thông tin thiết yếu:

~~~java
int[] values = {4, 7, 2, 9};

for (int i = 1; i < values.length; i++) {
    if (values[i] < values[i - 1]) {
        System.out.println("Có một cặp giảm tại vị trí " + i);
    }
}
~~~

Dùng iterator thuần túy trong ví dụ này sẽ không làm mất được nhu cầu biết vị trí trước và vị trí hiện tại. Ta vẫn phải tự lưu chỉ số hoặc phần tử trước đó. Vòng lặp theo chỉ số vì thế diễn đạt trực tiếp hơn.

Một trường hợp khác là xử lý một mảng có kích thước cố định:

~~~java
double[] temperatures = {28.5, 29.0, 27.8};
double highest = temperatures[0];

for (int i = 1; i < temperatures.length; i++) {
    if (temperatures[i] > highest) {
        highest = temperatures[i];
    }
}
~~~

Ở đây, mảng là kiểu dữ liệu cụ thể, thuật toán cần tìm giá trị lớn nhất và vòng lặp đã thể hiện đầy đủ quá trình. Không có lý do thực tế để xây dựng một kiểu iterator riêng.

Ví dụ giả định mảng có ít nhất một phần tử. Nếu đầu vào có thể rỗng, cần kiểm tra độ dài trước khi đọc `temperatures[0]`.

### Cẩn thận với vòng lặp theo chỉ số trên List

Không nên suy luận rằng mọi **List** đều truy cập theo chỉ số với chi phí như nhau. **ArrayList** hỗ trợ truy cập theo chỉ số hiệu quả; **LinkedList** phải đi qua các nút để tới vị trí cần tìm. Vì vậy, đoạn mã sau có thể gây tốn kém khi **names** là một **LinkedList** lớn:

~~~java
for (int i = 0; i < names.size(); i++) {
    process(names.get(i));
}
~~~

Nếu chỉ cần xử lý lần lượt từng phần tử và không cần vị trí, hãy ưu tiên for-each:

~~~java
for (String name : names) {
    process(name);
}
~~~

Cách viết này hoạt động với các triển khai **Iterable** và không buộc mã gọi phải dựa vào truy cập ngẫu nhiên. Nếu thuật toán thực sự cần truy cập theo chỉ số, hãy xác định rõ yêu cầu về cấu trúc dữ liệu; có thể dùng mảng, **ArrayList** hoặc kiểm tra đặc tính **RandomAccess** khi thiết kế API tổng quát.

## 3. Dấu hiệu cho thấy nên dùng iterator

Iterator trở nên hữu ích khi việc duyệt cần được tách khỏi cấu trúc lưu trữ hoặc khi bản thân quá trình duyệt có quy tắc riêng.

**Cần hỗ trợ nhiều cấu trúc dữ liệu.** Một thành phần có thể duyệt cây theo chiều sâu, danh sách liên kết hoặc tập kết quả được tạo ra theo nhu cầu. Nếu mã gọi chỉ cần một giao diện thống nhất, **Iterable**/**Iterator** giúp che chi tiết lưu trữ.

**Thứ tự duyệt không đơn giản là tăng chỉ số.** Duyệt cây theo chiều sâu, duyệt các nút theo thứ tự trung thứ tự, hoặc đi qua các phần tử được lọc theo quy tắc đều có thể cần trạng thái duyệt riêng.

**Nhiều nơi cần cùng một quy tắc duyệt.** Nếu nhiều lớp phải lặp lại logic tìm phần tử kế tiếp, việc gom logic vào iterator giúp tránh sao chép và giữ hành vi nhất quán.

**Cần nhiều con trỏ duyệt độc lập.** Mỗi lần gọi **iterator()** có thể tạo một iterator với trạng thái riêng. Hai iterator có thể tiến qua cùng một nguồn dữ liệu ở các vị trí khác nhau, tùy hợp đồng và cách triển khai của nguồn.

**Cần thao tác collection thông qua iterator.** **Iterator.remove()** có thể xóa phần tử vừa trả về nếu triển khai hỗ trợ. **ListIterator** còn cho phép đi tiến, đi lùi, thay thế hoặc chèn phần tử trong danh sách.

Ví dụ xóa các tên thỏa điều kiện trong lúc duyệt:

~~~java
List<String> mutableNames = new ArrayList<>(List.of("An", "", "Chi"));
Iterator<String> iterator = mutableNames.iterator();

while (iterator.hasNext()) {
    String name = iterator.next();

    if (name.isBlank()) {
        iterator.remove();
    }
}
~~~

**next()** trả về phần tử hiện tại và đưa iterator tiến lên. Sau đó, **remove()** xóa phần tử vừa được trả về. Cách này tuân theo giao thức của iterator; không nên gọi **mutableNames.remove(name)** tùy tiện trong vòng for-each vì thao tác đó sửa collection từ bên ngoài iterator đang duyệt.

Không cần tự viết iterator mới nếu Java collection đã cung cấp cách duyệt đáp ứng yêu cầu. Hãy thử for-each, **Iterator** hoặc **ListIterator** có sẵn trước; chỉ xây dựng iterator riêng khi cần cung cấp một quy tắc duyệt mà API hiện tại chưa có.

## 4. So sánh nhanh các lựa chọn

| Nhu cầu | Cách duyệt thường phù hợp | Lý do |
|---|---|---|
| Duyệt mọi phần tử của mảng | for-each hoặc for theo chỉ số | Mảng có cấu trúc và kích thước rõ ràng |
| Thuật toán cần vị trí phần tử | for theo chỉ số | Chỉ số là một phần của logic |
| Chỉ xử lý từng phần tử trong Collection | for-each | Mã gọi không cần quản lý trạng thái iterator |
| Duyệt một List mà không cần truy cập vị trí | for-each hoặc Iterator | Tránh giả định mọi List đều truy cập chỉ số nhanh |
| Xóa phần tử trong lúc duyệt | Iterator.remove() nếu được hỗ trợ, hoặc API chuyên dụng như removeIf | Thao tác được phối hợp với cơ chế duyệt |
| Duyệt hai chiều trong danh sách | ListIterator | Có previous(), next() và các thao tác cập nhật |
| Cung cấp thứ tự duyệt riêng cho cấu trúc dữ liệu | Iterator tùy chỉnh | Trạng thái và quy tắc duyệt được đóng gói |

Bảng này là hướng dẫn chọn điểm xuất phát, không phải quy tắc tuyệt đối. Hợp đồng của kiểu dữ liệu, yêu cầu hiệu năng và khả năng sửa đổi collection vẫn quyết định lựa chọn cuối cùng.

## 5. Thay đổi collection trong lúc duyệt

Một vòng lặp có thể đúng khi collection không thay đổi nhưng trở nên sai khi phần tử bị thêm hoặc xóa giữa chừng.

Ví dụ, xóa phần tử khỏi một danh sách theo chỉ số tăng dần có thể làm các phần tử dịch chuyển và khiến một phần tử bị bỏ qua:

~~~java
List<Integer> numbers = new ArrayList<>(List.of(1, 2, 3, 4));

for (int i = 0; i < numbers.size(); i++) {
    if (numbers.get(i) % 2 == 0) {
        numbers.remove(i);
    }
}
~~~

Sau khi xóa phần tử ở chỉ số **i**, phần tử kế tiếp dịch vào vị trí **i**. Vòng lặp tăng **i** nên có thể bỏ qua phần tử vừa dịch chuyển. Nếu mục tiêu là lọc danh sách, cách diễn đạt rõ hơn thường là:

~~~java
numbers.removeIf(number -> number % 2 == 0);
~~~

Nếu cần tự điều khiển quá trình duyệt và xóa, dùng **Iterator.remove()** như ví dụ trước. Lưu ý rằng **remove()** là thao tác tùy chọn: một số iterator không hỗ trợ và có thể ném **UnsupportedOperationException**. Theo hợp đồng iterator, chỉ được gọi **remove()** sau một lần **next()** hợp lệ và không được gọi lặp lại cho cùng phần tử.

Nhiều iterator của collection thông thường trong Java là **fail-fast**: nếu collection bị sửa đổi cấu trúc từ bên ngoài iterator trong lúc duyệt, iterator có thể ném **ConcurrentModificationException**. Cơ chế này giúp phát hiện một số lỗi sử dụng; nó không phải khóa đồng bộ và không bảo đảm phát hiện mọi thay đổi. Không được dựa vào ngoại lệ này để điều phối nhiều luồng.

Với truy cập đồng thời, hãy xem hợp đồng của collection cụ thể. Collection đồng thời có thể cung cấp cách duyệt theo ảnh chụp, duyệt nhất quán yếu hoặc một ngữ nghĩa khác. Nếu dùng collection thông thường từ nhiều luồng, cần thiết kế đồng bộ hoặc tạo bản chụp dữ liệu phù hợp với yêu cầu. Bản thân việc đổi từ vòng lặp theo chỉ số sang iterator không làm dữ liệu trở nên an toàn khi truy cập đồng thời.

## 6. Kiểm thử cả đường đi và trường hợp biên

Dù chọn vòng lặp hay iterator, hãy kiểm tra hành vi của thuật toán thay vì chỉ kiểm tra rằng vòng lặp kết thúc.

Với một hàm xử lý tuần tự, tối thiểu nên xét:

- **Collection rỗng:** không truy cập phần tử, kết quả phải theo đúng quy ước của hàm.
- **Một phần tử:** xử lý đúng phần tử duy nhất và không giả định có phần tử kế tiếp.
- **Nhiều phần tử:** bảo toàn thứ tự cần thiết, không bỏ sót hoặc xử lý lặp.
- **Phần tử trùng lặp hoặc null:** xác định rõ dữ liệu có cho phép chúng hay không và xử lý nhất quán.
- **Iterator đã hết phần tử:** **hasNext()** trả về **false**; gọi **next()** khi đã hết phải ném **NoSuchElementException**.
- **Thay đổi collection:** kiểm tra thao tác xóa qua iterator, thao tác sửa đổi từ bên ngoài và hành vi được collection quy định.
- **Nhiều lần duyệt:** kiểm tra mỗi lần gọi **iterator()** có trạng thái độc lập như API yêu cầu hay không.

Ví dụ kiểm tra iterator đã cạn:

~~~java
Iterator<String> iterator = List.of("A").iterator();

if (iterator.hasNext()) {
    System.out.println(iterator.next());
}

if (!iterator.hasNext()) {
    System.out.println("Đã duyệt hết");
}

// Gọi next() tại đây sẽ ném NoSuchElementException.
~~~

Khi tự cài đặt **Iterator**, hãy đặc biệt kiểm tra rằng **hasNext()** không làm mất phần tử, **next()** cập nhật trạng thái đúng một lần, và **next()** ném **NoSuchElementException** khi không còn phần tử. Nếu hỗ trợ **remove()**, cần kiểm tra cả trường hợp gọi sai thứ tự và trường hợp nguồn dữ liệu không cho phép xóa.

## 7. Quy trình chọn cách duyệt

Trước khi tạo một iterator mới, hãy tự hỏi:

1. Thuật toán có cần chỉ số hoặc vị trí cụ thể không? Nếu có, vòng lặp theo chỉ số có thể là lựa chọn rõ ràng.
2. Dữ liệu có phải mảng hoặc cấu trúc hỗ trợ truy cập theo chỉ số hiệu quả không? Nếu không chắc, tránh lặp qua **List** bằng **get(i)** chỉ vì giao diện có phương thức này.
3. Mã chỉ cần xử lý lần lượt từng phần tử? Hãy thử for-each trên **Iterable**.
4. Có cần xóa hoặc cập nhật phần tử trong khi duyệt không? Chọn iterator hoặc API chuyên dụng có hợp đồng phù hợp.
5. Có cần che cấu trúc lưu trữ, hỗ trợ nhiều thứ tự duyệt hoặc tái sử dụng quy tắc duyệt không? Khi đó iterator riêng có thể đáng giá.

Ví dụ, cộng tất cả số trong một mảng là bài toán phù hợp với vòng lặp đơn giản. Duyệt các nút của một cây theo thứ tự trung thứ tự là bài toán có trạng thái và quy tắc riêng, phù hợp hơn với iterator. Hai trường hợp đều là duyệt tuần tự, nhưng mức độ trừu tượng cần thiết khác nhau.

## 8. Những lỗi lựa chọn thường gặp

- **Tạo lớp iterator cho một vòng lặp chỉ dùng một lần:** làm tăng mã và số khái niệm mà không cải thiện khả năng thay thế cấu trúc dữ liệu.
- **Dùng chỉ số trên mọi List:** có thể gây giảm hiệu năng nghiêm trọng với cấu trúc không hỗ trợ truy cập ngẫu nhiên.
- **Nhầm cú pháp for-each với vòng lặp không dùng iterator:** với **Iterable**, Java vẫn sử dụng iterator ở phía dưới.
- **Sửa collection trực tiếp trong for-each:** có thể gây **ConcurrentModificationException** hoặc hành vi không đúng; hãy dùng iterator hoặc API chuyên dụng.
- **Coi fail-fast là cơ chế đồng bộ:** **ConcurrentModificationException** không bảo vệ dữ liệu giữa các luồng.
- **Chọn iterator chỉ vì đang học mẫu Iterator:** mẫu thiết kế chỉ hữu ích khi nó giải quyết một nhu cầu thực tế.

## Tự đánh giá

1. Khi tính tổng các phần tử của một mảng số, vì sao vòng lặp đơn giản thường đủ?
2. Vì sao vòng lặp **for (i = 0; i < list.size(); i++)** có thể không phù hợp với một biến kiểu **List**?
3. For-each trên một đối tượng **Iterable** của Java sử dụng cơ chế nào?
4. Vì sao không nên gọi trực tiếp **list.remove(...)** trong khi đang duyệt **list** bằng for-each?
5. **ConcurrentModificationException** có chứng minh rằng chương trình đã được bảo vệ trước truy cập đồng thời không?

**Gợi ý trả lời:** Vòng lặp theo chỉ số phù hợp khi vị trí là một phần của thuật toán và truy cập theo chỉ số có chi phí phù hợp. Một **List** có thể là **LinkedList**, nơi **get(i)** không phải thao tác truy cập ngẫu nhiên hiệu quả. For-each trên **Iterable** dùng **Iterator**. Sửa collection từ bên ngoài iterator có thể làm iterator fail-fast phát hiện thay đổi cấu trúc; nếu cần xóa khi duyệt, hãy dùng **Iterator.remove()** khi được hỗ trợ hoặc API như **removeIf**. **ConcurrentModificationException** chỉ là cơ chế phát hiện lỗi best-effort, không phải bảo đảm đồng bộ.
