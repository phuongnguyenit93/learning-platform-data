# Viết cách gọi API và assertion trước phần triển khai

Trong bước Đỏ (Red) của Test-Driven Development (TDD), lập trình viên mô tả hành vi mong muốn bằng cách viết kiểm thử trước khi triển khai chức năng. Một cách hiệu quả để làm việc này là bắt đầu từ góc nhìn của người sử dụng thành phần: viết cách gọi API mà client mong muốn, sau đó viết assertion xác nhận kết quả hoặc tác động cần có.

Đoạn kiểm thử đầu tiên đóng vai trò như một bản hợp đồng có thể thực thi. Nó cho thấy thành phần cần cung cấp thao tác nào, nhận dữ liệu gì, trả về điều gì và xử lý trường hợp không hợp lệ ra sao. Khi API và assertion được viết rõ, nhóm có thể thảo luận thiết kế dựa trên cách sử dụng thực tế trước khi chọn cấu trúc triển khai.

## 1. Mục tiêu của bước Red

Một bước Red có chất lượng cần đạt ba mục tiêu:

1. **Diễn đạt hành vi từ phía người gọi:** test thể hiện cách client sử dụng chức năng qua giao diện công khai hoặc hợp đồng cần cung cấp.
2. **Xác nhận kết quả cụ thể:** assertion nói rõ giá trị, trạng thái hoặc tác động mong đợi.
3. **Thất bại vì lý do đúng:** khi chạy, test thất bại do hành vi chưa được triển khai hoặc chưa đáp ứng yêu cầu.

Chẳng hạn, yêu cầu “chuẩn hóa từ khóa tìm kiếm” chưa đủ cụ thể. Người viết test cần làm rõ chuẩn hóa có nghĩa là bỏ khoảng trắng đầu cuối, gộp nhiều khoảng trắng liên tiếp và chuyển chữ Latin sang chữ thường hay không. Sau khi thống nhất quy tắc, test có thể gọi `normalizer.normalize("  Red   Green ")` và khẳng định kết quả phải là `"red green"`.

Test nên mô tả điều client quan sát được. Nếu test phụ thuộc vào tên biến, thuật toán nội bộ hoặc một phương thức private, nó sẽ hạn chế khả năng thay đổi thiết kế mà không mang lại bảo vệ tương ứng cho hành vi.

## 2. Thiết kế API từ cách gọi của client

Trước khi viết phần triển khai, hãy hình dung một client đơn giản sẽ sử dụng chức năng như thế nào. Từ cách gọi đó, xác định các phần của hợp đồng:

- **Tên thành phần và thao tác:** tên lớp, hàm hoặc endpoint thể hiện đúng ý nghĩa nghiệp vụ.
- **Đầu vào:** tham số cần thiết, kiểu dữ liệu, đơn vị, giới hạn và điều kiện hợp lệ.
- **Đầu ra:** giá trị trả về hoặc kiểu kết quả cho biết thao tác thành công, thất bại hay cần xử lý thêm.
- **Lỗi:** trường hợp nào bị từ chối, ngoại lệ hoặc mã lỗi nào là một phần của hợp đồng.
- **Tác động:** trạng thái nào được thay đổi, sự kiện nào được phát ra hoặc phụ thuộc nào được gọi.

Hãy chọn API nhỏ nhất đủ diễn đạt hành vi đang kiểm tra. Nếu một hàm chỉ cần chuẩn hóa chuỗi, không cần thiết kế thêm cấu hình, factory hoặc tầng service phức tạp. Nếu chức năng cần phụ thuộc như repository hay cổng thanh toán, hãy đưa chúng vào qua giao diện rõ ràng để test có thể thay thế bằng test double.

### API là hợp đồng, không phải bản phác thảo toàn bộ triển khai

Trong TDD, có thể quyết định chữ ký phương thức và kiểu trả về trước khi biết thuật toán. Điều này giúp kiểm tra xem giao diện có tự nhiên khi được gọi hay không.

Ví dụ, hai cách gọi sau có thể diễn đạt cùng một hành vi nhưng tạo ra trải nghiệm khác nhau:

```java
normalizer.normalize(rawQuery);
```

```java
normalizer.executeNormalizationProcess(rawQuery, true, false, null);
```

Cách gọi đầu tiên thể hiện mục đích rõ hơn và không buộc client hiểu những tham số kỹ thuật không cần thiết. Các tùy chọn chỉ nên xuất hiện nếu chúng là một phần thực sự của yêu cầu.

Không nên cố thiết kế API cho mọi khả năng tương lai. Bắt đầu từ một trường hợp cụ thể, để test tiếp theo cho thấy khi nào cần mở rộng. Khi yêu cầu chưa rõ về kiểu lỗi, tính lặp an toàn hoặc trạng thái trả về, ghi nhận câu hỏi và làm rõ trước khi biến giả định thành assertion.

## 3. Viết test theo Arrange–Act–Assert

Một cấu trúc đơn giản giúp test dễ đọc là Arrange–Act–Assert (AAA):

1. **Arrange:** chuẩn bị dữ liệu và đối tượng cần thiết.
2. **Act:** gọi API mà client sẽ sử dụng.
3. **Assert:** xác nhận kết quả hoặc tác động mong đợi.

Ví dụ về cách tổ chức:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void normalizesSearchQuery() {
    // Arrange
    SearchQueryNormalizer normalizer = new SearchQueryNormalizer();
    String rawQuery = "  Red   Green ";

    // Act
    String result = normalizer.normalize(rawQuery);

    // Assert
    assertEquals("red green", result);
}
```

Tên test mô tả hành vi, dữ liệu đầu vào cho thấy tình huống, lời gọi API thể hiện cách sử dụng và assertion xác nhận chính xác kết quả. Khi test thất bại, người đọc có thể hiểu vấn đề mà không cần lần theo nhiều lớp triển khai.

Không phải test nào cũng cần ba khối được chú thích. Với test ngắn, cấu trúc có thể tự thể hiện qua các dòng mã. Điều quan trọng là phần chuẩn bị, hành động và xác nhận không bị trộn lẫn đến mức khó hiểu.

## 4. Ví dụ Red hoàn chỉnh với JUnit 5

Giả sử hệ thống cần chuẩn hóa từ khóa tìm kiếm theo các quy tắc đã thống nhất:

- Bỏ khoảng trắng ở đầu và cuối chuỗi.
- Gộp nhiều khoảng trắng liên tiếp thành một khoảng trắng.
- Chuyển chữ Latin sang chữ thường bằng quy tắc locale ổn định.
- Từ chối đầu vào `null` bằng `IllegalArgumentException`.

### Viết test và cách gọi API trước

Tạo test mô tả hành vi qua giao diện mong muốn:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class SearchQueryNormalizerTest {
    private final SearchQueryNormalizer normalizer =
        new SearchQueryNormalizer();

    @Test
    void trimsCollapsesWhitespaceAndLowercases() {
        String result = normalizer.normalize("  Red   Green ");

        assertEquals("red green", result);
    }

    @Test
    void rejectsNullInput() {
        assertThrows(IllegalArgumentException.class,
            () -> normalizer.normalize(null));
    }
}
```

Đoạn test đã đưa ra một quyết định thiết kế: client tạo `SearchQueryNormalizer`, gọi `normalize` với chuỗi và nhận lại một chuỗi đã chuẩn hóa. Test thứ hai xác định cách API phản hồi với `null`. Nếu hợp đồng muốn trả về một kết quả lỗi thay vì ném ngoại lệ, hãy thể hiện lựa chọn đó trong kiểu kết quả và assertion.

### Tạo khung tối thiểu để test có thể biên dịch

Nếu lớp chưa tồn tại, test sẽ chưa biên dịch. Lỗi biên dịch không phải trạng thái Red hữu ích vì assertion chưa được thực thi. Hãy tạo chữ ký tối thiểu để test chạy được, chưa cần viết thuật toán:

```java
final class SearchQueryNormalizer {
    String normalize(String input) {
        return input;
    }
}
```

Với khung này, test đầu tiên biên dịch nhưng thất bại: kết quả thực tế vẫn là `"  Red   Green "`, trong khi mong đợi là `"red green"`. Test thứ hai cũng thất bại vì phương thức chưa ném `IllegalArgumentException` khi nhận `null`. Đây là Red có ý nghĩa: API đã tồn tại ở mức tối thiểu và kiểm thử chỉ ra hành vi còn thiếu.

Ở bước tiếp theo của chu trình, lập trình viên sẽ triển khai lượng mã tối thiểu để test chuyển sang Green. Trong bước Red, trọng tâm là làm rõ cách gọi API và assertion trước khi viết thuật toán.

## 5. Chọn assertion phù hợp với hợp đồng

Assertion là phần diễn đạt rõ nhất kết quả mong đợi. Hãy chọn assertion theo loại hành vi đang kiểm tra.

| Hành vi | Assertion JUnit 5 thường dùng | Điều cần xác nhận |
|---|---|---|
| Giá trị trả về | `assertEquals(expected, actual)` | Kết quả chính xác theo hợp đồng |
| Điều kiện đúng/sai | `assertTrue(condition)`, `assertFalse(condition)` | Một quy tắc được thỏa mãn hoặc bị từ chối |
| Giá trị rỗng | `assertNull(actual)`, `assertNotNull(actual)` | API có hoặc không có kết quả |
| Ngoại lệ | `assertThrows(Type.class, executable)` | Loại lỗi được công bố trong hợp đồng |
| Nhiều điều kiện độc lập | `assertAll(...)` | Nhiều thuộc tính của cùng một kết quả |
| Phần tử trong collection | `assertIterableEquals(expected, actual)` | Nội dung và thứ tự của danh sách khi thứ tự có ý nghĩa |

Ví dụ kiểm tra ngoại lệ:

```java
assertThrows(IllegalArgumentException.class,
    () -> normalizer.normalize(null));
```

Chỉ kiểm tra thông điệp ngoại lệ khi nội dung đó là một phần của hợp đồng mà client cần dựa vào. Nếu thông điệp chỉ phục vụ ghi log hoặc chẩn đoán nội bộ, kiểm tra chính xác câu chữ sẽ làm test dễ hỏng khi diễn đạt được cải thiện.

Với kết quả có nhiều thuộc tính độc lập, `assertAll` có thể giúp báo cáo nhiều sai khác trong một lần chạy:

```java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

assertAll(
    () -> assertEquals("red green", result.normalizedText()),
    () -> assertEquals(2, result.wordCount()),
    () -> assertTrue(result.isSearchable())
);
```

Chỉ dùng cách này khi các thuộc tính cùng mô tả một kết quả và có thể kiểm tra độc lập. Nếu mỗi assertion đại diện cho một quy tắc khác nhau hoặc cần dữ liệu thiết lập khác nhau, hãy tách thành các test riêng.

## 6. Viết assertion độc lập với cách triển khai

Một assertion tốt kiểm tra kết quả theo yêu cầu, không tính lại kết quả bằng chính logic đang được kiểm tra. Nếu test gọi cùng một hàm trợ giúp để tạo cả expected và actual, một lỗi trong hàm đó có thể khiến cả hai cùng sai mà test vẫn xanh.

Ví dụ, nếu yêu cầu quy định một truy vấn có hai từ sau chuẩn hóa, hãy viết rõ giá trị mong đợi `"red green"`. Không nên gọi `normalizer.normalize(...)` để tạo expected rồi so sánh với lần gọi thứ hai.

Hãy ưu tiên các khẳng định sau:

- So sánh giá trị đầu ra với kết quả đã xác định từ quy tắc.
- Kiểm tra trạng thái công khai sau thao tác, nếu đó là một phần của hành vi.
- Kiểm tra tác động quan trọng như một giao dịch được lưu hoặc một sự kiện được phát ra.
- Xác nhận phụ thuộc không được gọi khi yêu cầu không hợp lệ và hợp đồng yêu cầu dừng sớm.

Tránh khẳng định chi tiết nội bộ như một phương thức private được gọi bao nhiêu lần, một biến có tên gì hoặc thuật toán dùng vòng lặp nào. Những điều đó thường không phải điều client cần biết.

## 7. Kiểm tra cả kết quả, trạng thái và tác động phụ

Giá trị trả về không phải lúc nào cũng mô tả toàn bộ hành vi. Một thao tác có thể trả về thành công nhưng cập nhật dữ liệu sai hoặc gọi phụ thuộc nhiều lần.

Ví dụ, nếu API `reservationService.confirm(id)` xác nhận đặt chỗ, hợp đồng có thể bao gồm:

- Kết quả trả về biểu thị đặt chỗ đã xác nhận.
- Trạng thái đặt chỗ được lưu là `CONFIRMED`.
- Ghế được giữ đúng một lần.
- Cổng thanh toán chỉ được gọi một lần.

Khi viết test, hãy xác định tác động nào thật sự thuộc hợp đồng và khẳng định chúng một cách rõ ràng. Test double hữu ích để quan sát tương tác qua ranh giới như cổng thanh toán hoặc message publisher. Không nên mock tất cả lời gọi giữa các lớp nội bộ vì điều đó buộc test theo sát cấu trúc triển khai.

Nếu hành vi thay đổi dữ liệu trong cơ sở dữ liệu, có thể kiểm tra qua repository hoặc truy vấn trạng thái sau thao tác trong kiểm thử tích hợp. Nếu test đơn vị chỉ kiểm tra logic quyết định, hãy thay repository bằng fake hoặc mock phù hợp và kiểm tra hợp đồng ở mức của thành phần.

## 8. Làm cho trạng thái Red đáng tin cậy

Không phải mọi lần chạy thất bại đều là một Red tốt. Test có thể đỏ vì thiếu import, cấu hình sai, dữ liệu không được chuẩn bị hoặc môi trường không sẵn sàng. Trước khi xem thất bại là bằng chứng, hãy kiểm tra nguyên nhân.

Một quy trình ngắn:

1. Xác nhận test mới được JUnit phát hiện và có thể biên dịch.
2. Chạy riêng test hoặc nhóm test liên quan để rút ngắn phản hồi.
3. Đọc lỗi assertion và xác nhận actual khác expected theo đúng quy tắc đang mô tả.
4. Nếu test thất bại vì lỗi setup hoặc môi trường, sửa điều kiện kiểm thử rồi chạy lại.
5. Ghi nhận trạng thái Red khi test đã thực thi và thất bại vì hành vi chưa có hoặc chưa đúng.

Ví dụ, test mong đợi `"red green"` nhưng nhận `"  Red   Green "` cho thấy hàm chưa chuẩn hóa chuỗi. Ngược lại, lỗi `cannot find symbol: SearchQueryNormalizer` chỉ cho biết API khung chưa tồn tại; cần thêm chữ ký tối thiểu trước khi đánh giá hành vi.

Không sửa assertion để khớp với kết quả sai của chương trình chỉ nhằm làm test xanh. Khi actual khác expected, hãy xem lại yêu cầu và test; nếu hợp đồng ban đầu đúng, giữ nguyên assertion và triển khai mã để đáp ứng nó.

## 9. Những sai lầm thường gặp khi viết API và assertion trước

- **Thiết kế quá nhiều API:** thêm nhiều tham số và tùy chọn chưa được yêu cầu làm giao diện khó dùng. Bắt đầu từ trường hợp client cần nhất.
- **Tên API không diễn đạt ý nghĩa:** tên như `process()` hoặc `execute()` không cho biết hành vi. Chọn động từ gắn với nghiệp vụ.
- **Đầu vào và đơn vị không rõ:** số tiền, thời lượng hoặc tỷ lệ không nói rõ đơn vị có thể dẫn đến test và triển khai hiểu khác nhau.
- **Expected không độc lập:** dùng chính logic sản phẩm để tính expected khiến test có thể lặp lại cùng lỗi.
- **Assertion quá rộng:** chỉ kiểm tra kết quả khác `null` có thể bỏ qua giá trị sai.
- **Assertion quá chặt vào nội bộ:** kiểm tra lời gọi private hoặc cấu trúc lớp làm test cản trở refactor.
- **Chấp nhận lỗi biên dịch là Red:** khi test chưa biên dịch, assertion chưa được chạy nên chưa chứng minh hành vi sai.
- **Không kiểm tra tác động phụ:** giá trị trả về đúng nhưng dữ liệu hoặc dịch vụ bên ngoài bị thay đổi sai.
- **Gộp nhiều hành vi vào một test:** khi thất bại khó xác định quy tắc nào bị vi phạm.

## 10. Khi API là HTTP hoặc dịch vụ bên ngoài

Nguyên tắc thiết kế theo góc nhìn client cũng áp dụng cho API HTTP. Test nên mô tả request mà client gửi và response mà hợp đồng quy định, chẳng hạn:

- Phương thức và đường dẫn: `POST /reservations`.
- Phần thân request: mã đặt chỗ và danh sách ghế.
- Mã trạng thái: `201 Created` khi tạo thành công hoặc mã lỗi phù hợp khi dữ liệu không hợp lệ.
- Phần thân response: mã định danh và trạng thái đặt chỗ.
- Tác động: dữ liệu được lưu hoặc không được lưu theo kết quả.

Với kiểm thử controller hoặc contract, hãy gửi request qua client kiểm thử và assertion trên status, header, body hoặc trạng thái lưu trữ cần thiết. Với kiểm thử đơn vị của service, gọi trực tiếp API của lớp và dùng test double cho các phụ thuộc. Không nên để test đơn vị gọi dịch vụ thật qua mạng nếu mục tiêu chỉ là kiểm tra quyết định nội bộ.

## 11. Checklist trước khi chuyển sang Green

| Câu hỏi | Tiêu chí đạt |
|---|---|
| API có thể được gọi tự nhiên từ client không? | Tên, tham số và kiểu trả về thể hiện rõ mục đích |
| Hợp đồng đã rõ chưa? | Đầu vào hợp lệ, lỗi và tác động được mô tả |
| Test có thể biên dịch không? | Có chữ ký tối thiểu cho API nếu cần |
| Assertion có chính xác không? | Expected được xác định độc lập và phản ánh yêu cầu |
| Test có tập trung vào hành vi không? | Không phụ thuộc chi tiết triển khai nội bộ |
| Red có đúng nguyên nhân không? | Test chạy và thất bại vì hành vi chưa được đáp ứng |
| Tác động phụ quan trọng đã được xét chưa? | Trạng thái và tương tác thuộc hợp đồng được xác nhận |

Khi những điểm này đã rõ, test đầu tiên trở thành bản mô tả có thể chạy của API mà client cần. Nhóm có thể bước sang Green với một mục tiêu cụ thể: viết lượng mã tối thiểu để đáp ứng assertion, sau đó refactor khi toàn bộ kiểm thử vẫn xanh.
