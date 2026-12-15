# Phân biệt hành vi đang tồn tại với hành vi đúng theo yêu cầu

Khi làm việc với mã nguồn có sẵn (legacy code), một trong những việc khó nhất là xác định điều gì cần được giữ lại và điều gì cần được sửa. Chương trình đang chạy có thể đã hình thành nhiều hành vi qua thời gian: một số phản ánh đúng quy tắc nghiệp vụ, một số là lỗi, một số chưa được tài liệu hóa nhưng hệ thống khác đang dựa vào. Nếu xem mọi kết quả hiện tại là đúng, nhóm có thể đóng băng lỗi cũ thành hợp đồng. Nếu chỉ dựa vào một yêu cầu mới mà bỏ qua cách hệ thống đang được sử dụng, thay đổi có thể phá vỡ khả năng tương thích.

Trong Test-Driven Development (TDD), cần phân biệt hai câu hỏi:

- **Hệ thống hiện đang làm gì?** Đây là hành vi quan sát được từ mã và môi trường hiện tại.
- **Theo yêu cầu, hệ thống phải làm gì?** Đây là hành vi đúng cần được bảo vệ theo quy tắc nghiệp vụ, tiêu chí chấp nhận và hợp đồng đã thống nhất.

Hai câu trả lời có thể giống hoặc khác nhau. Test đặc tả hành vi hiện tại (characterization test) giúp ghi lại câu trả lời thứ nhất. Test theo yêu cầu giúp xác định câu trả lời thứ hai. Khi chúng khác nhau, sự khác biệt phải được hiểu và quyết định có chủ đích trước khi sửa mã.

## 1. Phân biệt quan sát và kỳ vọng

Hãy bắt đầu bằng cách ghi rõ nguồn của mỗi kết luận:

| Khái niệm | Câu hỏi | Nguồn bằng chứng |
|---|---|---|
| Hành vi đang tồn tại | Với đầu vào này, phiên bản hiện tại trả về gì hoặc tạo tác động gì? | Chạy chương trình, test hiện có, log, dữ liệu và caller |
| Hành vi đúng theo yêu cầu | Với cùng điều kiện, kết quả nào được mong đợi? | Quy tắc nghiệp vụ, acceptance criteria, hợp đồng API, chủ sở hữu nghiệp vụ |
| Hành vi tương thích cần giữ | Thành phần hoặc người dùng nào đang dựa vào kết quả hiện tại? | Caller, tích hợp, dữ liệu đã lưu, tài liệu và thỏa thuận vận hành |
| Hành vi chưa xác định | Yêu cầu hoặc bằng chứng có đủ để kết luận không? | Khoảng trống cần làm rõ với người có thẩm quyền |

Ví dụ, một hàm tính giảm giá hiện trả về 5% khi đơn có ít nhất năm sản phẩm. Đây là quan sát. Nếu yêu cầu nói thành viên được giảm thêm 2%, kết quả mong đợi có thể là 7%. Việc mã hiện trả về 5% không chứng minh rằng 5% là đúng; nó chỉ cho biết một điểm khác biệt cần điều tra.

Không dùng các câu như “hệ thống luôn làm vậy” hoặc “đây chắc chắn là bug” làm bằng chứng duy nhất. Hãy gắn mỗi nhận định với đầu vào, kết quả, nguồn yêu cầu và tác động thực tế.

## 2. Phân loại hành vi hiện tại trước khi thay đổi

Một hành vi hiện tại có thể thuộc một trong các nhóm sau:

| Nhóm | Mô tả | Cách xử lý |
|---|---|---|
| Đúng và được yêu cầu | Mã đang đáp ứng quy tắc đã thống nhất | Bảo vệ bằng test |
| Sai so với yêu cầu | Mã tạo kết quả khác tiêu chí chấp nhận | Viết test theo kết quả đúng rồi sửa |
| Chưa được mô tả nhưng có caller dựa vào | Hành vi chưa có tài liệu nhưng đang được sử dụng | Đánh giá tương thích trước khi thay đổi |
| Hành vi không ổn định | Kết quả phụ thuộc thời gian, thứ tự, môi trường hoặc trạng thái | Tìm nguyên nhân và xác định hợp đồng cần có |
| Hành vi chưa rõ | Bằng chứng hoặc yêu cầu mâu thuẫn, thiếu trường hợp | Làm rõ với người sở hữu quy tắc trước khi đóng băng |

Một số hành vi sai vẫn có thể đã trở thành phụ thuộc bên ngoài. Ví dụ, API cũ trả mã lỗi LEGACY-17 dù tài liệu mới yêu cầu INVALID-ORDER. Nếu client đang phân nhánh theo mã cũ, thay ngay có thể gây sự cố tích hợp. Nhóm cần quyết định cách chuyển đổi, phiên bản API hoặc giai đoạn tương thích. Việc duy trì tạm thời một hành vi vì lý do tương thích không biến nó thành quy tắc nghiệp vụ đúng.

## 3. Dùng characterization test để ghi lại điều đang xảy ra

Characterization test mô tả kết quả của chương trình hiện tại với đầu vào cụ thể. Nó đặc biệt hữu ích khi mã cũ thiếu tài liệu hoặc khó hiểu và nhóm cần một điểm tựa trước khi refactor.

Một characterization test tốt:

- Gọi qua giao diện có thể quan sát được, chẳng hạn API công khai hoặc phương thức được caller sử dụng.
- Dùng dữ liệu đầu vào rõ ràng và có thể tái tạo.
- Ghi lại kết quả hoặc tác động có ý nghĩa.
- Nêu rõ test đang ghi nhận hành vi hiện tại, chưa kết luận hành vi đó đúng.
- Không phụ thuộc vào phương thức riêng tư hoặc cấu trúc nội bộ không cần thiết.

Ví dụ, mã cũ tính giảm giá theo số lượng và trạng thái thành viên:

~~~java
public final class LegacyDiscountCalculator {
    public long discountFor(
        long subtotalInCents,
        int itemCount,
        boolean member
    ) {
        if (itemCount >= 10) {
            return subtotalInCents * 10 / 100;
        }
        if (itemCount >= 5) {
            return subtotalInCents * 5 / 100;
        }
        if (member) {
            return subtotalInCents * 2 / 100;
        }
        return 0L;
    }
}
~~~

Một test đặc tả kết quả hiện tại:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class LegacyDiscountCharacterizationTest {
    private final LegacyDiscountCalculator calculator =
        new LegacyDiscountCalculator();

    @Test
    void recordsCurrentResultForMemberWithFiveItems() {
        long actual = calculator.discountFor(100_000L, 5, true);

        assertEquals(5_000L, actual);
    }
}
~~~

Test trên ghi lại điều đang xảy ra: với subtotal 100.000 đồng, năm sản phẩm và khách hàng thành viên, kết quả hiện tại là 5.000 đồng. Nó không nói rằng 5.000 đồng là chính sách đúng. Nhánh itemCount >= 5 trả về sớm nên ưu đãi thành viên không được cộng thêm.

Khi đọc một characterization test, hãy giữ nhãn và tên test trung thực. Tên như recordsCurrentResultForMemberWithFiveItems cho biết đây là quan sát. Nếu sau đó xác nhận quy tắc đúng là 7%, test phải được thay đổi hoặc chuyển thành test hồi quy cho hành vi mới, không giữ nguyên kỳ vọng cũ chỉ vì nó đã từng xanh.

## 4. Tìm nguồn của yêu cầu đúng

Không nên suy ra hành vi đúng chỉ từ implementation hoặc test cũ. Hãy tìm nguồn có thẩm quyền:

- Acceptance criteria của yêu cầu đang triển khai.
- Quy tắc nghiệp vụ do product owner hoặc chuyên gia miền xác nhận.
- Hợp đồng API hoặc sự kiện đã công bố.
- Quy định pháp lý, chính sách giá hoặc điều khoản đã phê duyệt.
- Hành vi của caller và tích hợp đang hoạt động.
- Tài liệu vận hành và quyết định thiết kế còn hiệu lực.

Khi các nguồn mâu thuẫn, hãy ghi nhận mâu thuẫn thay vì tự chọn một cách hiểu. Ví dụ, tài liệu nói thành viên được giảm thêm 2%, nhưng hợp đồng API cũ chỉ mô tả một mức giảm duy nhất. Cần làm rõ “giảm thêm” là cộng phần trăm, cộng số tiền hay chọn mức cao hơn.

### Viết yêu cầu thành ví dụ cụ thể

Một yêu cầu có thể chuyển thành bảng đầu vào và kết quả mong đợi:

| Subtotal | Số sản phẩm | Thành viên | Giảm theo số lượng | Giảm thành viên | Tổng giảm mong đợi |
|---:|---:|---|---:|---:|---:|
| 100.000 | 4 | Không | 0% | 0% | 0 |
| 100.000 | 4 | Có | 0% | 2% | 2.000 |
| 100.000 | 5 | Không | 5% | 0% | 5.000 |
| 100.000 | 5 | Có | 5% | 2% | 7.000 |
| 100.000 | 10 | Có | 10% | 2% | 12.000 |

Bảng này giả định chính sách nói ưu đãi thành viên được cộng thêm trên cùng subtotal. Nếu quy tắc thực tế dùng thứ tự hoặc cơ sở tính khác, hãy sửa ví dụ theo yêu cầu đã xác nhận. Những giả định như thứ tự tính, làm tròn và mức giảm tối đa cần được ghi rõ vì chúng ảnh hưởng kết quả.

## 5. Viết test theo yêu cầu và nhận diện sai lệch

Sau khi xác nhận yêu cầu, viết test thể hiện kết quả mong đợi. Test này có thể thất bại trên mã cũ; đó là bằng chứng hữu ích cho khoảng cách giữa implementation và yêu cầu.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class DiscountRequirementTest {
    @Test
    void addsMemberDiscountToVolumeDiscount() {
        LegacyDiscountCalculator calculator =
            new LegacyDiscountCalculator();

        long actual = calculator.discountFor(100_000L, 5, true);

        assertEquals(7_000L, actual);
    }
}
~~~

Với implementation hiện tại, test thất bại vì actual là 5.000 đồng trong khi expected là 7.000 đồng. Đây không phải flaky test: đầu vào và kết quả hiện tại có thể tái lập; test đang phát hiện một khác biệt có chủ đích giữa implementation và yêu cầu.

Thông báo thất bại nên được đọc theo ba phần:

1. **Expected:** kết quả theo yêu cầu đã xác nhận.
2. **Actual:** kết quả mà phiên bản hiện tại tạo ra.
3. **Điều kiện:** dữ liệu đầu vào đã làm lộ khác biệt.

Không sửa expected thành 5.000 chỉ để test xanh nếu yêu cầu 7.000 đã được xác nhận. Ngược lại, nếu yêu cầu chưa rõ, không tự chọn 7.000 rồi xem test đỏ là bằng chứng mã sai. Cần giải quyết câu hỏi nghiệp vụ trước.

## 6. Sửa mã theo Red–Green–Refactor

Khi test theo yêu cầu đã được xác nhận và thất bại trên mã hiện tại, hãy sửa phần nhỏ nhất cần thiết.

Một implementation đơn giản có thể tính hai khoản giảm riêng rồi cộng lại:

~~~java
public final class DiscountCalculator {
    public long discountFor(
        long subtotalInCents,
        int itemCount,
        boolean member
    ) {
        if (subtotalInCents < 0 || itemCount < 0) {
            throw new IllegalArgumentException(
                "subtotal and item count must be non-negative"
            );
        }

        int volumePercent = itemCount >= 10
            ? 10
            : itemCount >= 5 ? 5 : 0;
        int memberPercent = member ? 2 : 0;

        long volumeDiscount = subtotalInCents * volumePercent / 100;
        long memberDiscount = subtotalInCents * memberPercent / 100;

        return Math.min(
            subtotalInCents,
            volumeDiscount + memberDiscount
        );
    }
}
~~~

Test theo yêu cầu có thể chuyển sang lớp mới:

~~~java
@Test
void addsMemberDiscountToVolumeDiscount() {
    DiscountCalculator calculator = new DiscountCalculator();

    assertEquals(
        7_000L,
        calculator.discountFor(100_000L, 5, true)
    );
}
~~~

Sau khi test xanh, tiếp tục bổ sung các giá trị biên: bốn và năm sản phẩm, chín và mười sản phẩm, thành viên và không phải thành viên, subtotal bằng 0 và trường hợp tổng giảm bị giới hạn. Nếu có thay đổi cách làm tròn hoặc thứ tự tính, hãy viết ví dụ riêng.

### Phân biệt ba bước

| Bước | Câu hỏi | Kết quả |
|---|---|---|
| Red | Test theo yêu cầu đã xác nhận có chỉ ra thiếu sót không? | Test thất bại với expected/actual có ý nghĩa |
| Green | Thay đổi tối thiểu có làm hành vi đúng theo yêu cầu không? | Test mới và test liên quan thành công |
| Refactor | Có thể làm thiết kế rõ hơn mà giữ kết quả không? | Mã dễ hiểu hơn, toàn bộ test vẫn xanh |

Không gộp việc đổi cấu trúc lớn với việc sửa quy tắc nghiệp vụ nếu có thể tách chúng. Tách bước giúp reviewer biết phần nào thay đổi hành vi và phần nào chỉ cải thiện thiết kế.

## 7. Khi hành vi cũ chưa được tài liệu hóa nhưng có người đang dùng

Một hành vi có thể không đúng với yêu cầu mới nhưng đã trở thành một phần của giao diện mà caller dựa vào. Ví dụ:

- Một client bên ngoài đang đọc một mã lỗi cũ.
- Một báo cáo kế toán dựa vào cách làm tròn hiện tại.
- Một file xuất có thứ tự cột chưa được mô tả nhưng được hệ thống khác nhập vào.
- Một webhook gửi trường bổ sung mà đối tác đang sử dụng.

Trước khi thay đổi, hãy xác định caller, tần suất sử dụng, mức độ quan trọng và khả năng phối hợp nâng cấp. Có thể cần:

1. Giữ tương thích trong một giai đoạn.
2. Bổ sung trường hoặc mã mới thay vì đổi ngay trường cũ.
3. Tạo phiên bản API hoặc schema mới.
4. Phát cảnh báo deprecation và thời hạn chuyển đổi.
5. Chuyển caller theo từng bước và theo dõi việc sử dụng.
6. Loại bỏ hành vi cũ sau khi không còn phụ thuộc.

Test tương thích có thể bảo vệ giao diện cũ trong giai đoạn chuyển đổi. Hãy đặt tên rõ rằng test đang bảo vệ compatibility, không phải quy tắc nghiệp vụ cuối cùng. Khi thời hạn hỗ trợ kết thúc, cập nhật hoặc xóa test cùng với việc loại bỏ hợp đồng cũ.

## 8. Không đóng băng mọi hành vi hiện tại thành test

Một rủi ro lớn khi tiếp nhận legacy code là viết characterization test cho tất cả kết quả quan sát được rồi xem chúng như tiêu chuẩn. Điều đó có thể khiến lỗi cũ trở nên khó sửa hơn.

Trước khi giữ một kết quả hiện tại, hãy hỏi:

- Có yêu cầu hoặc hợp đồng nào xác nhận kết quả này không?
- Có caller nào đang dựa vào nó không?
- Đây là hành vi nghiệp vụ, chi tiết triển khai hay lỗi ngẫu nhiên?
- Nếu thay đổi, người dùng hoặc hệ thống nào bị ảnh hưởng?
- Có cách chuyển đổi tương thích không?
- Test nên ghi nhận hiện trạng tạm thời hay bảo vệ hành vi cuối cùng?

Ví dụ, một hàm sắp xếp kết quả hiện trả về thứ tự khác nhau giữa các lần chạy vì dùng cấu trúc không bảo đảm thứ tự. Không nên ghi lại một thứ tự tình cờ thành expected cố định. Hãy xác định yêu cầu có cần thứ tự không. Nếu có, quy định khóa sắp xếp ổn định; nếu không, test nên so sánh tập kết quả thay vì thứ tự.

Tương tự, không ghi lại thời điểm hệ thống hiện tại, ID ngẫu nhiên hoặc nội dung lỗi phụ thuộc môi trường như một kết quả cố định nếu chúng không thuộc hợp đồng.

## 9. Kiểm tra qua giao diện công khai thay vì chi tiết nội bộ

Characterization test có thể trở nên mong manh nếu nó gọi phương thức riêng tư hoặc xác minh mọi bước nội bộ. Ưu tiên điểm vào mà caller thực sự sử dụng:

- API công khai của lớp.
- Use case hoặc application service.
- Giao diện dòng lệnh.
- Endpoint hoặc message handler.
- File hoặc sự kiện được công bố.

Ví dụ, nếu caller sử dụng DiscountCalculator.discountFor, hãy test phương thức đó. Không cần kiểm tra thứ tự các hàm private như calculateVolumeDiscount rồi calculateMemberDiscount, trừ khi các bước đó có hợp đồng độc lập.

Test qua giao diện công khai giúp refactor nội bộ mà vẫn bảo vệ hành vi. Khi cần khoanh vùng, có thể bổ sung test hẹp cho một policy hoặc đối tượng miền thay vì để một test lớn kiểm tra mọi chi tiết.

## 10. Sử dụng dữ liệu đại diện và trường hợp biên

Để phân biệt hiện trạng và yêu cầu, dữ liệu cần đủ nhỏ để thấy rõ điều kiện làm thay đổi kết quả.

Với giảm giá theo số lượng:

| Điều kiện | Giá trị đại diện | Điều cần xác minh |
|---|---:|---|
| Dưới ngưỡng đầu | 4 sản phẩm | Không có giảm theo số lượng |
| Đúng ngưỡng đầu | 5 sản phẩm | Bắt đầu giảm 5% |
| Ngay dưới ngưỡng cao | 9 sản phẩm | Vẫn giảm 5% |
| Đúng ngưỡng cao | 10 sản phẩm | Chuyển sang 10% |
| Thành viên | true/false | Khoản giảm thành viên được áp dụng theo yêu cầu |
| Subtotal bằng 0 | 0 đồng | Tổng giảm không âm và không vượt subtotal |

Trong mỗi test, thay đổi một điều kiện chính và giữ dữ liệu khác ổn định. Nếu một quy tắc cần tổ hợp nhiều điều kiện, ghi rõ tổ hợp đó trong tên test hoặc bảng dữ liệu.

JUnit 5 hỗ trợ parameterized test cho các trường hợp cùng một quy tắc:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class VolumeDiscountRequirementTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @ParameterizedTest
    @CsvSource({
        "4, 0",
        "5, 5000",
        "9, 5000",
        "10, 10000"
    })
    void appliesVolumeDiscountAtTheCorrectThreshold(
        int itemCount,
        long expectedDiscount
    ) {
        assertEquals(
            expectedDiscount,
            calculator.discountFor(100_000L, itemCount, false)
        );
    }
}
~~~

Các giá trị expected được viết rõ từ bảng yêu cầu, không tính bằng cách gọi lại cùng công thức production. Điều này giúp tránh test và mã sản phẩm cùng mắc một lỗi.

## 11. Xử lý khi yêu cầu và test hiện có mâu thuẫn

Khi một test cũ thất bại sau khi viết test theo yêu cầu mới, đừng xóa test cũ ngay. Hãy phân loại:

| Test cũ đang bảo vệ | Yêu cầu mới | Quyết định cần đưa ra |
|---|---|---|
| Quy tắc đúng, test vẫn phù hợp | Cùng quy tắc | Giữ test |
| Hành vi cũ là bug đã xác nhận | Yêu cầu sửa bug | Cập nhật test thành kết quả đúng và giữ test hồi quy |
| Hành vi cũ là hợp đồng tương thích | Yêu cầu thay đổi có kế hoạch | Giữ test compatibility trong thời gian chuyển đổi |
| Test phụ thuộc chi tiết triển khai | Không liên quan đến hợp đồng | Refactor test để kiểm tra hành vi công khai |
| Kỳ vọng cũ không có nguồn xác nhận | Yêu cầu chưa rõ | Làm rõ trước khi thay đổi kỳ vọng |

Khi cập nhật một test, ghi nhận lý do trong commit hoặc mô tả thay đổi. Reviewer cần biết test đổi vì quy tắc nghiệp vụ đã thay đổi, vì lỗi cũ được sửa hay vì test trước đó khóa vào implementation.

## 12. Quy trình làm việc với mã nguồn có sẵn

Một quy trình thực hành an toàn:

1. Xác định caller và đường đi của hành vi cần thay đổi.
2. Đọc yêu cầu, acceptance criteria và hợp đồng liên quan.
3. Chạy phiên bản hiện tại với dữ liệu đại diện để ghi nhận hành vi.
4. Viết characterization test cho kết quả hiện tại có ý nghĩa.
5. Phân loại từng hành vi: đúng, sai, tương thích, không ổn định hoặc chưa rõ.
6. Làm rõ mọi mâu thuẫn với người sở hữu quy tắc.
7. Viết test theo yêu cầu đã xác nhận; chấp nhận test đỏ nếu mã hiện tại sai.
8. Sửa mã tối thiểu để test theo yêu cầu xanh.
9. Chạy test hiện có và phân loại các test cũ thất bại.
10. Refactor từng bước, giữ test bảo vệ hợp đồng công khai.
11. Nếu có thay đổi tương thích, triển khai theo lộ trình và giữ test compatibility phù hợp.
12. Ghi lại quyết định về hành vi cũ bị loại bỏ hoặc được duy trì.

## 13. Danh sách tự kiểm tra

- [ ] Tôi đã tách điều quan sát được khỏi điều được yêu cầu.
- [ ] Mỗi kết luận về hành vi có nguồn bằng chứng cụ thể.
- [ ] Characterization test ghi lại hiện trạng mà không tự khẳng định nó đúng.
- [ ] Quy tắc mong đợi đã được xác nhận với nguồn có thẩm quyền.
- [ ] Các trường hợp biên và dữ liệu đại diện được chọn rõ ràng.
- [ ] Test theo yêu cầu thể hiện expected độc lập với implementation.
- [ ] Khi expected và actual khác nhau, nguyên nhân được phân loại trước khi sửa.
- [ ] Hành vi cũ có caller phụ thuộc đã được đánh giá về tương thích.
- [ ] Test tập trung vào giao diện công khai và kết quả quan sát được.
- [ ] Test cũ được giữ, cập nhật hoặc loại bỏ với lý do rõ ràng.
- [ ] Thay đổi hành vi được tách khỏi refactor khi có thể.
- [ ] Test hồi quy được giữ cho lỗi đã xác nhận và sửa.

Làm việc an toàn với mã nguồn có sẵn đòi hỏi phân biệt điều chương trình đang làm với điều sản phẩm phải làm. Characterization test ghi lại hiện trạng; yêu cầu đã xác nhận định nghĩa kết quả đúng; test hồi quy bảo vệ hành vi sau khi sửa. Khi xem xét cả caller và hợp đồng tương thích, nhóm có thể sửa lỗi có chủ đích mà không vô tình biến hành vi cũ thành tiêu chuẩn hoặc phá vỡ những tích hợp vẫn đang hoạt động.
