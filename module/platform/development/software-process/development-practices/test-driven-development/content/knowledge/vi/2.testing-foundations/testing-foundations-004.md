# Phần mềm đang được kiểm thử, dữ liệu vào và kết quả mong đợi

Trong chương **Nền tảng kiểm thử**, mỗi test cần nói rõ ba điều: phần mềm nào đang được kiểm tra, dữ liệu và trạng thái nào được đưa vào, và kết quả nào được xem là đúng. Đây là nền tảng để thực hành mô tả hành vi bằng test thất bại, viết mã đủ dùng rồi cải thiện thiết kế theo chu trình Red–Green–Refactor.

Bài học thuộc mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`, tập trung vào thực hành Test-Driven Development theo chu trình Red–Green–Refactor: mô tả hành vi bằng test thất bại, viết mã đủ dùng rồi cải thiện thiết kế. Người học sẽ dùng JUnit, test double, kiểm thử trường hợp biên và xử lý phụ thuộc để tạo phản hồi nhanh, thay đổi mã an toàn.

## 1. Ba thành phần của một test

Một test có thể được hiểu là một phép thử có điều kiện đầu vào rõ ràng và tiêu chí đánh giá cụ thể:

| Thành phần | Ý nghĩa | Câu hỏi cần trả lời |
|---|---|---|
| Phần mềm đang được kiểm thử (System Under Test – SUT) | Hàm, lớp, dịch vụ, API hoặc thành phần mà test muốn kiểm tra | Chính xác thành phần nào chịu trách nhiệm cho hành vi này? |
| Dữ liệu vào (input) | Tham số, trạng thái ban đầu, cấu hình và phản hồi từ các phụ thuộc có ảnh hưởng đến lần chạy | Test đưa dữ liệu nào vào, trong điều kiện nào? |
| Kết quả mong đợi (expected result) | Hành vi quan sát được mà đặc tả yêu cầu | Điều gì phải xảy ra để test được xem là đạt? |

Khi chạy test, ta thu được **kết quả thực tế** (actual result). Assertion so sánh kết quả thực tế với kết quả mong đợi. Nếu hai bên không khớp, test thất bại và cung cấp thông tin về hành vi chưa đúng.

Không phải test nào cũng chỉ kiểm tra một giá trị trả về. Kết quả mong đợi có thể là:

- Giá trị hoặc cấu trúc dữ liệu được trả về.
- Một ngoại lệ cụ thể khi dữ liệu vi phạm điều kiện.
- Trạng thái được cập nhật, chẳng hạn số dư tài khoản sau giao dịch.
- Một sự kiện hoặc thông điệp được phát ra.
- Một tương tác ở ranh giới với hệ thống bên ngoài, chẳng hạn yêu cầu thanh toán được gửi đúng một lần.

Vì vậy, trước khi viết assertion, hãy xác định hành vi có thể quan sát từ bên ngoài SUT. Điều này giúp test tập trung vào hợp đồng của phần mềm thay vì phụ thuộc vào cách cài đặt bên trong.

## 2. Xác định đúng phần mềm đang được kiểm thử

SUT là phạm vi mà test đang đánh giá. Phạm vi này có thể nhỏ hoặc lớn tùy loại kiểm thử:

- Với unit test, SUT thường là một hàm hoặc một lớp. Ví dụ: `ShippingFeeCalculator` tính phí vận chuyển từ khối lượng và lựa chọn giao nhanh.
- Với integration test, SUT có thể là một dịch vụ cùng phần tích hợp với cơ sở dữ liệu hoặc một thành phần khác.
- Với API test, SUT có thể là một endpoint. Đầu vào khi đó gồm phương thức HTTP, đường dẫn, header, nội dung request và trạng thái dữ liệu liên quan.

Hãy mô tả ranh giới SUT đủ cụ thể. Câu “kiểm tra chức năng đặt hàng” có phạm vi quá rộng nếu test thực tế chỉ kiểm tra cách tính tổng tiền. Có thể viết rõ hơn: “kiểm tra `OrderTotalCalculator` tính tổng từ các dòng hàng và khoản giảm giá”. Khi phạm vi rõ, người đọc biết test đang chịu trách nhiệm xác nhận điều gì và lỗi cần được tìm ở đâu.

Đầu vào cũng không chỉ là các tham số truyền trực tiếp vào hàm. Tùy SUT, đầu vào còn có thể gồm:

- Trạng thái ban đầu, ví dụ giỏ hàng đang có những sản phẩm nào.
- Cấu hình, ví dụ giới hạn giao dịch hoặc múi giờ.
- Dữ liệu được đọc từ repository.
- Phản hồi từ dịch vụ thanh toán hoặc dịch vụ bên thứ ba.
- Thời điểm hiện tại, số ngẫu nhiên hoặc trạng thái môi trường.

Nếu một yếu tố có thể làm thay đổi kết quả, hãy đưa nó vào phần chuẩn bị test hoặc kiểm soát nó bằng một phụ thuộc giả phù hợp. Nếu bỏ sót yếu tố này, test có thể lúc đạt lúc thất bại hoặc chỉ kiểm tra được một tình huống không đại diện.

## 3. Chọn dữ liệu vào có chủ đích

Một bộ test tốt không cần liệt kê mọi giá trị có thể có. Nó chọn các trường hợp đại diện cho quy tắc nghiệp vụ, các nhóm dữ liệu tương đương và những điểm dễ phát sinh lỗi.

### Nhóm dữ liệu tương đương

Chia miền đầu vào thành các nhóm mà phần mềm được kỳ vọng xử lý theo cùng một quy tắc. Chẳng hạn, với khối lượng vận chuyển, có thể có nhóm từ 1 đến 1.000 gram, nhóm từ 1.001 đến 5.000 gram, nhóm trên 5.000 gram và nhóm không hợp lệ. Chọn ít nhất một giá trị đại diện trong mỗi nhóm để kiểm tra quy tắc chính.

### Giá trị biên

Lỗi thường xuất hiện ở chỗ chuyển từ nhóm này sang nhóm khác. Nếu quy tắc đổi tại 1.000 gram, hãy thử giá trị ngay dưới, đúng tại và ngay trên ngưỡng: 999, 1.000 và 1.001 gram. Làm tương tự với các giới hạn khác. Cách chọn này giúp phát hiện lỗi dùng nhầm `<` với `<=`, hoặc đặt sai điều kiện chuyển nhóm.

### Dữ liệu không hợp lệ và trường hợp đặc biệt

Kiểm tra giá trị rỗng, thiếu, âm, bằng không, sai định dạng hoặc vượt giới hạn khi các trường hợp đó thuộc hợp đồng của SUT. Với nhiều đầu vào, cân nhắc các kết hợp có ý nghĩa, ví dụ giao thường và giao nhanh ở cùng một mức khối lượng. Không cần tạo mọi tổ hợp nếu chúng không đại diện cho quy tắc riêng.

### Tính xác định và khả năng lặp lại

Một test nên cho cùng kết quả khi chạy lại với cùng điều kiện. Nếu SUT phụ thuộc vào thời gian, số ngẫu nhiên, mạng hoặc dịch vụ bên ngoài, hãy cố định thời gian, đặt seed khi phù hợp, hoặc thay phụ thuộc bằng test double. Tránh để test dựa vào dữ liệu dùng chung có thể thay đổi bởi test khác.

## 4. Ví dụ: mô tả đầu vào và kết quả mong đợi

Giả sử yêu cầu nghiệp vụ quy định phí vận chuyển như sau:

- Khối lượng phải lớn hơn 0 gram; nếu không, hàm ném `IllegalArgumentException`.
- Từ 1 đến 1.000 gram: phí cơ bản là 20.000 đồng.
- Từ 1.001 đến 5.000 gram: phí cơ bản là 35.000 đồng.
- Trên 5.000 gram: phí cơ bản là 50.000 đồng.
- Chọn giao nhanh thì cộng thêm 15.000 đồng vào phí cơ bản.

SUT trong ví dụ là phương thức `calculate` của `ShippingFeeCalculator`. Hai đầu vào tường minh là `weightGrams` và `express`. Kết quả mong đợi được xác định từ quy tắc nghiệp vụ, độc lập với mã cài đặt:

| Khối lượng (gram) | Giao nhanh | Kết quả mong đợi |
|---:|:---:|---:|
| 1 | Không | 20.000 đồng |
| 1.000 | Không | 20.000 đồng |
| 1.001 | Không | 35.000 đồng |
| 5.000 | Không | 35.000 đồng |
| 5.001 | Không | 50.000 đồng |
| 1.000 | Có | 35.000 đồng |
| 0 hoặc -1 | Không | Ném `IllegalArgumentException` |

Các giá trị 1.000, 1.001, 5.000 và 5.001 kiểm tra hai phía của ngưỡng. Trường hợp giao nhanh xác nhận phụ phí được cộng vào phí cơ bản. Trường hợp không hợp lệ xác nhận điều kiện đầu vào được thực thi. Bảng này cũng ghi rõ đơn vị gram và đồng, tránh hiểu nhầm dữ liệu hoặc kết quả.

## 5. Viết test với JUnit 5

Trong TDD, ta chuyển các quy tắc trên thành test trước khi hoàn thiện phần cài đặt. `@ParameterizedTest` giúp chạy cùng một hành vi với nhiều bộ dữ liệu; `@CsvSource` cung cấp các cột đầu vào và kết quả mong đợi. `assertEquals` so sánh phí thực tế, còn `assertThrows` xác nhận trường hợp đầu vào không hợp lệ.

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ShippingFeeCalculatorTest {
    private final ShippingFeeCalculator calculator = new ShippingFeeCalculator();

    @ParameterizedTest
    @CsvSource({
        "1, false, 20000",
        "1000, false, 20000",
        "1001, false, 35000",
        "5000, false, 35000",
        "5001, false, 50000",
        "1000, true, 35000"
    })
    void calculatesFeeFromWeightAndDeliveryType(
            int weightGrams, boolean express, int expectedFee) {
        assertEquals(expectedFee, calculator.calculate(weightGrams, express));
    }

    @ParameterizedTest
    @ValueSource(ints = {0, -1})
    void rejectsNonPositiveWeight(int weightGrams) {
        assertThrows(
                IllegalArgumentException.class,
                () -> calculator.calculate(weightGrams, false)
        );
    }
}
```

Các số trong `@CsvSource` là kết quả mong đợi được ghi trực tiếp theo đặc tả. Không nên gọi lại một hàm tính phí khác trong production code để tạo `expectedFee`: nếu hai hàm dùng chung một quy tắc sai, test có thể vẫn đạt dù kết quả không đúng nghiệp vụ.

Một cách cài đặt tối thiểu để chuyển test sang trạng thái đạt có thể như sau:

```java
public final class ShippingFeeCalculator {
    public int calculate(int weightGrams, boolean express) {
        if (weightGrams <= 0) {
            throw new IllegalArgumentException("Khối lượng phải lớn hơn 0");
        }

        int baseFee;
        if (weightGrams <= 1_000) {
            baseFee = 20_000;
        } else if (weightGrams <= 5_000) {
            baseFee = 35_000;
        } else {
            baseFee = 50_000;
        }

        return express ? baseFee + 15_000 : baseFee;
    }
}
```

Ví dụ này dùng `int` để biểu diễn số tiền theo đồng và khối lượng theo gram. Trong hệ thống thực tế, hãy chọn kiểu dữ liệu và đơn vị phù hợp với miền nghiệp vụ, đồng thời ghi rõ quy tắc làm tròn nếu có phép tính phần lẻ.

## 6. Đặt test vào chu trình Red–Green–Refactor

1. **Red – viết test thất bại:** Chọn một hành vi cụ thể, ghi dữ liệu vào và kết quả mong đợi, rồi chạy test. Test có thể chưa biên dịch vì API chưa tồn tại, hoặc biên dịch được nhưng thất bại ở assertion. Khi test chạy được, hãy chắc chắn nó thất bại vì hành vi cần bổ sung chứ không phải do chuẩn bị dữ liệu sai.
2. **Green – viết mã đủ dùng:** Cài đặt phần nhỏ nhất để test mới đạt. Chạy lại test vừa viết và toàn bộ test liên quan để phát hiện hồi quy.
3. **Refactor – cải thiện thiết kế:** Khi test đã đạt, đổi tên biến, tách quy tắc, loại bỏ lặp hoặc làm rõ cấu trúc. Không đổi hành vi đã mô tả. Chạy lại test sau mỗi thay đổi có ý nghĩa.

Sau khi một trường hợp đạt, bổ sung các trường hợp biên và dữ liệu không hợp lệ. Mỗi test mới nên bảo vệ một quy tắc có thể giải thích được. Nếu test thất bại, đọc thông tin assertion để xác định giá trị đầu vào, kết quả mong đợi và kết quả thực tế; đừng sửa expected chỉ để làm test xanh khi chưa kiểm tra lại đặc tả.

## 7. Khi SUT có phụ thuộc

Nếu SUT gọi cơ sở dữ liệu, đồng hồ hệ thống, dịch vụ thanh toán hoặc API bên ngoài, kết quả có thể bị ảnh hưởng bởi các thành phần đó. Hãy xác định phụ thuộc nào thuộc phạm vi test và phụ thuộc nào cần kiểm soát.

**Test double** là đối tượng thay thế được dùng trong test để kiểm soát hoặc quan sát một phụ thuộc. Một số dạng thường gặp:

- **Stub:** trả về phản hồi đã định trước, ví dụ dịch vụ tồn kho luôn trả về số lượng 5 trong test.
- **Fake:** có cài đặt đơn giản nhưng hoạt động được, ví dụ repository lưu dữ liệu trong bộ nhớ.
- **Mock:** cho phép xác minh tương tác có ý nghĩa ở ranh giới, ví dụ yêu cầu gửi thanh toán được phát ra với đúng số tiền.

Với hành vi phụ thuộc thời gian, có thể truyền `Clock` vào SUT và dùng đồng hồ cố định trong test. Với hành vi phụ thuộc dữ liệu lưu trữ, có thể dùng fake repository trong unit test và dành integration test để kiểm tra kết nối thật. Chọn test double theo mục tiêu kiểm thử; tránh mock mọi lời gọi nội bộ vì test sẽ dễ hỏng khi cấu trúc mã thay đổi dù hành vi bên ngoài vẫn đúng.

## 8. Những lỗi thường gặp khi xác định input và expected result

- **Chỉ kiểm tra trường hợp thuận lợi:** test không bao phủ ngưỡng, dữ liệu không hợp lệ hoặc nhánh nghiệp vụ khác. Hãy đối chiếu từng quy tắc với ít nhất một trường hợp kiểm tra.
- **Không ghi rõ đơn vị hoặc điều kiện ban đầu:** `1000` có thể là gram hay kilogram; một số tiền có thể trước hoặc sau thuế. Ghi đơn vị, trạng thái và cấu hình cần thiết ngay trong test.
- **Tự tính expected bằng cùng logic với SUT:** cách này có thể lặp lại cùng một lỗi. Lấy expected từ ví dụ được duyệt, quy tắc nghiệp vụ hoặc kết quả đã xác minh độc lập.
- **Kiểm tra chi tiết cài đặt thay vì hành vi:** test gọi hoặc xác minh quá nhiều phương thức nội bộ. Ưu tiên đầu ra, trạng thái và tương tác thuộc hợp đồng quan sát được.
- **Để môi trường quyết định kết quả:** test phụ thuộc thời gian thật, mạng hoặc dữ liệu dùng chung dễ chập chờn. Cố định đầu vào và cô lập phụ thuộc cần thiết.
- **Gộp nhiều hành vi không liên quan vào một test:** khi thất bại khó xác định quy tắc nào bị vi phạm. Chia test theo hành vi, đồng thời dùng test tham số hóa khi nhiều bộ dữ liệu kiểm tra cùng một quy tắc.

## 9. Danh sách kiểm tra trước khi xem test là hoàn chỉnh

- [ ] Đã nêu rõ SUT và ranh giới của nó.
- [ ] Đã liệt kê đầu vào tường minh cùng trạng thái, cấu hình hoặc phản hồi phụ thuộc có ảnh hưởng.
- [ ] Đã xác định kết quả mong đợi theo đặc tả, gồm cả ngoại lệ hoặc tác động trạng thái khi phù hợp.
- [ ] Đã kiểm tra ít nhất các nhóm dữ liệu chính và giá trị biên quan trọng.
- [ ] Expected được xác định độc lập với logic production code.
- [ ] Test có thể chạy lặp lại với cùng kết quả.
- [ ] Test mô tả hành vi quan sát được và hỗ trợ vòng Red–Green–Refactor nhanh.

Khi SUT, dữ liệu vào và kết quả mong đợi được xác định rõ, test trở thành mô tả có thể chạy được của hành vi phần mềm. Nhờ đó, JUnit cung cấp phản hồi nhanh, test double giúp kiểm soát phụ thuộc, và các trường hợp biên bảo vệ những quy tắc dễ sai trong quá trình thay đổi mã.
