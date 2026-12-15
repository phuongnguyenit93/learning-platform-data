# Nguồn xác định kết quả đúng (test oracle) và giới hạn của ví dụ

Một kiểm thử chỉ có ý nghĩa khi ta có cơ sở để biết kết quả nào là đúng. Trong kiểm thử phần mềm, **test oracle** (nguồn xác định kết quả đúng) là quy tắc, dữ liệu, mô hình hoặc cơ chế dùng để đánh giá kết quả thực tế của chương trình có phù hợp với hành vi mong đợi hay không. Oracle có thể cung cấp một giá trị đầu ra chính xác, một tập điều kiện phải thỏa mãn hoặc mối quan hệ giữa nhiều lần chạy.

Trong TDD, oracle là nền tảng để viết kiểm thử trước khi triển khai. Ở bước Red, lập trình viên cần mô tả một hành vi bằng kết quả mong đợi có căn cứ. Nếu kết quả mong đợi được đoán tùy ý, kiểm thử có thể thất bại nhưng không chỉ ra lỗi thật; nếu oracle phản ánh sai yêu cầu, bước Green có thể khiến mã tuân theo một quy tắc sai. Vì vậy, cần xác định nguồn của kết quả mong đợi trước khi dựa vào kiểm thử để định hướng thiết kế.

## Phân biệt oracle, test case, dữ liệu và assertion

Các khái niệm này liên quan nhưng có vai trò khác nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Test oracle | Cơ sở xác định điều gì được xem là đúng. | Quy tắc lịch Gregory xác định năm nhuận. |
| Test case | Một tình huống kiểm thử gồm điều kiện, đầu vào và tiêu chí kết quả. | Với năm `1900`, kết quả `isLeapYear` phải là `false`. |
| Test data | Dữ liệu được đưa vào khi chạy kiểm thử. | Số nguyên `1900`. |
| Assertion | Lệnh kiểm tra kết quả thực tế có thỏa tiêu chí mong đợi. | `assertFalse(isLeapYear(1900))`. |

Oracle có thể là một giá trị cụ thể như `false`, nhưng cũng có thể là một quy tắc rộng hơn. Chẳng hạn, với chức năng sắp xếp, oracle có thể yêu cầu kết quả được sắp tăng dần và chứa đúng các phần tử đầu vào. Không phải lúc nào cũng cần hoặc có thể viết sẵn toàn bộ kết quả mong đợi cho mọi đầu vào.

## Các nguồn xác định kết quả đúng

### Đặc tả và quy tắc nghiệp vụ

Đây thường là nguồn phù hợp nhất cho phần mềm nghiệp vụ. Đặc tả API, tiêu chí chấp nhận, quy định tính phí, chính sách phân quyền hoặc quy trình đã được người có thẩm quyền thống nhất có thể cung cấp kết quả mong đợi.

Ví dụ, nếu chính sách quy định “tài khoản bị khóa không được tạo phiên đăng nhập”, kiểm thử có thể xác nhận yêu cầu đăng nhập của tài khoản bị khóa bị từ chối. Cần làm rõ thêm các chi tiết thuộc hợp đồng như loại lỗi, mã trạng thái hoặc thông báo có được cam kết hay không. Không nên tự đưa chi tiết triển khai thành yêu cầu nếu người dùng và hệ thống không phụ thuộc vào chi tiết đó.

### Ví dụ đã được xác nhận

Chuyên gia nghiệp vụ, khách hàng hoặc chủ sở hữu sản phẩm có thể cung cấp các ví dụ đầu vào và kết quả đã thống nhất. Đây là nguồn hữu ích khi yêu cầu được diễn đạt bằng tình huống thực tế. Mỗi ví dụ nên ghi rõ điều kiện áp dụng và lý do kết quả đó đúng.

Ví dụ đã duyệt vẫn chỉ bao phủ những trường hợp được nêu. Một vài ví dụ không tự động định nghĩa toàn bộ hành vi cho mọi đầu vào; cần suy ra quy tắc chung và bổ sung các trường hợp ở ranh giới của quy tắc.

### Tiêu chuẩn, thuật toán tham chiếu và bộ dữ liệu chuẩn

Với định dạng dữ liệu, giao thức, thuật toán hoặc phép tính theo tiêu chuẩn, có thể dùng tài liệu chính thức và bộ kiểm thử tham chiếu được công bố cùng tiêu chuẩn. Chẳng hạn, một bộ test vector đã được xác nhận cho thuật toán mã hóa cung cấp cặp đầu vào và đầu ra để đối chiếu.

Nguồn tham chiếu phải đúng phiên bản và đúng phạm vi sử dụng. Một ví dụ trên blog hoặc một đoạn mã tìm thấy trên Internet không trở thành oracle đáng tin chỉ vì nó cho ra kết quả có vẻ hợp lý. Cần kiểm tra xuất xứ, thẩm quyền và các điều kiện đi kèm.

### Triển khai tham chiếu độc lập

Đôi khi có thể so sánh chương trình đang kiểm thử với một triển khai khác đã được kiểm chứng. Đây là kiểm thử vi sai (*differential testing*). Ví dụ, hai bộ phân tích cú pháp độc lập có thể được chạy với cùng đầu vào để phát hiện trường hợp kết quả khác nhau.

Hai triển khai chỉ hữu ích khi đủ độc lập. Nếu cả hai sao chép cùng thuật toán, cùng giả định hoặc cùng lỗi từ một nguồn, chúng có thể cho cùng kết quả sai. Khi có thể, hãy đối chiếu thêm với tiêu chuẩn, dữ liệu chuẩn hoặc các tính chất đã được xác nhận.

### Bất biến và tính chất của kết quả

Khi không biết chính xác đầu ra cho từng đầu vào, ta có thể xác định những tính chất mà mọi kết quả hợp lệ phải thỏa mãn. Những tính chất đó đóng vai trò oracle từng phần.

Ví dụ, sau khi sắp xếp một danh sách số, có thể kiểm tra:

- Mỗi phần tử đứng trước phải nhỏ hơn hoặc bằng phần tử đứng sau.
- Kết quả có cùng số lượng phần tử như đầu vào.
- Kết quả chứa đúng các phần tử đầu vào, kể cả số lần xuất hiện của phần tử trùng.

Các tính chất này có thể phát hiện nhiều lỗi mà không cần viết trước danh sách kết quả cho từng bộ dữ liệu. Tuy nhiên, một tính chất riêng lẻ thường chưa đủ. Chỉ kiểm tra danh sách đã tăng dần chẳng hạn vẫn có thể chấp nhận một danh sách bị mất phần tử; vì vậy cần kết hợp các bất biến phù hợp.

### Đánh giá của con người

Một số đầu ra không có đáp án máy móc duy nhất, như mức độ dễ đọc của giao diện, chất lượng bản dịch hoặc tính phù hợp của nội dung. Khi đó, chuyên gia hoặc người dùng có thể đóng vai trò oracle thông qua tiêu chí đánh giá, quy trình duyệt hoặc so sánh có hướng dẫn.

Đánh giá của con người cần tiêu chí rõ, người đánh giá phù hợp và cách xử lý bất đồng. Nếu có thể kiểm tra được những phần khách quan như cấu trúc, giới hạn độ dài hoặc trường bắt buộc, hãy tự động hóa các phần đó để dành đánh giá thủ công cho phần cần phán đoán.

## Ví dụ: xác định oracle cho hàm kiểm tra năm nhuận

Giả sử hệ thống cần xác định một năm dương lịch theo lịch Gregory có phải năm nhuận hay không. Quy tắc của lịch Gregory là:

1. Năm chia hết cho `400` là năm nhuận.
2. Năm chia hết cho `100` nhưng không chia hết cho `400` không phải năm nhuận.
3. Các năm còn lại chia hết cho `4` là năm nhuận; những năm khác không phải năm nhuận.

Quy tắc lịch là nguồn oracle. Từ đó, ta chọn các ví dụ đại diện cho từng nhánh và các ranh giới thế kỷ:

| Năm | Kết quả mong đợi | Lý do |
|---:|---|---|
| `2024` | `true` | Chia hết cho `4`, không chia hết cho `100`. |
| `2023` | `false` | Không chia hết cho `4`. |
| `1900` | `false` | Chia hết cho `100`, không chia hết cho `400`. |
| `2000` | `true` | Chia hết cho `400`. |
| `2100` | `false` | Thế kỷ không chia hết cho `400`. |
| `2400` | `true` | Thế kỷ chia hết cho `400`. |

Các giá trị này không được chọn ngẫu nhiên. Chúng đại diện cho các nhánh trong quy tắc, đặc biệt là trường hợp thế kỷ thường bị xử lý sai nếu chỉ dùng điều kiện chia hết cho `4`.

Với JUnit 5, có thể chuyển các ví dụ thành kiểm thử tham số:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.api.Test;

class LeapYearTest {
    @ParameterizedTest
    @CsvSource({
            "2024, true",
            "2023, false",
            "1900, false",
            "2000, true",
            "2100, false",
            "2400, true"
    })
    void followsGregorianLeapYearRules(int year, boolean expected) {
        assertEquals(expected, LeapYear.isLeapYear(year));
    }

    @Test
    void rejectsYearOutsideSupportedDomain() {
        assertThrows(
                IllegalArgumentException.class,
                () -> LeapYear.isLeapYear(0)
        );
    }
}
```

Ví dụ giả định API chỉ nhận năm dương; miền đầu vào này cần được ghi rõ trong hợp đồng. Nếu hệ thống cần hỗ trợ cách đánh số năm khác hoặc lịch khác, oracle và kiểm thử phải được điều chỉnh theo quy ước đó. Đầu ra mong đợi trong `CsvSource` được ghi trực tiếp từ quy tắc lịch đã xác nhận, không gọi lại hàm sản phẩm để tự tính đáp án.

Một triển khai đơn giản để các kiểm thử trên hướng tới có thể là:

```java
public final class LeapYear {
    private LeapYear() {}

    public static boolean isLeapYear(int year) {
        if (year < 1) {
            throw new IllegalArgumentException("Year must be positive");
        }

        return year % 400 == 0
                || (year % 4 == 0 && year % 100 != 0);
    }
}
```

Trong TDD, kiểm thử nên được viết từ quy tắc trước khi hoàn thiện phần triển khai. Có thể bắt đầu bằng một trường hợp như năm `2023`, xác nhận kiểm thử thất bại khi chưa có hàm, rồi bổ sung từng nhánh của quy tắc bằng các kiểm thử tiếp theo. Khi đã có đủ nhánh, chạy lại toàn bộ bộ kiểm thử trước và sau refactor.

## Giới hạn của việc dùng một vài ví dụ

Một ví dụ chứng minh hành vi ở một điểm cụ thể của miền đầu vào. Nó không chứng minh chương trình đúng với mọi đầu vào. Với hàm năm nhuận, chỉ kiểm thử `2024` có thể bỏ qua lỗi xử lý các năm thế kỷ. Với phép tính tiền, chỉ thử một số tiền thông thường có thể bỏ sót quy tắc làm tròn hoặc giá trị sát ngưỡng.

Những giới hạn thường gặp gồm:

**Độ bao phủ quá hẹp.** Một số ít ví dụ có thể tập trung vào trường hợp dễ nghĩ đến và bỏ qua giá trị biên, dữ liệu rỗng, dữ liệu sai định dạng, số âm, giá trị cực lớn hoặc tổ hợp điều kiện. Hãy suy ra các nhóm đầu vào và nhánh quyết định từ quy tắc, sau đó chọn ví dụ đại diện cho từng nhóm quan trọng.

**Oracle không độc lập với mã được kiểm thử.** Nếu kiểm thử gọi chính hàm sản phẩm để tạo giá trị mong đợi, phép so sánh có thể luôn đúng dù hàm sai. Tương tự, sao chép nguyên xi thuật toán triển khai vào phần tính expected có nguy cơ lặp lại cùng lỗi. Nên lấy expected từ đặc tả, dữ liệu chuẩn hoặc phép tính độc lập đã được xác nhận.

**Đặc tả hoặc ví dụ ban đầu đã sai.** Kiểm thử có thể chạy ổn định và vẫn xác nhận một hành vi sai nếu người viết hiểu nhầm yêu cầu hoặc nguồn tham chiếu lỗi thời. Khi có tranh chấp, cần quay lại chủ sở hữu quy tắc hoặc nguồn tiêu chuẩn có thẩm quyền; không dùng kết quả hiện tại của chương trình làm bằng chứng rằng kết quả đó đúng.

**Assertion quá yếu.** Kiểm tra kết quả khác `null`, danh sách không rỗng hoặc mã trạng thái thuộc một tập quá rộng có thể để lọt lỗi quan trọng. Assertion cần phản ánh điều kiện người dùng hoặc thành phần gọi thực sự phụ thuộc vào.

**Kết quả phụ thuộc độ chính xác và cách biểu diễn.** Số thực, tiền tệ, thời gian và dữ liệu đa ngôn ngữ cần quy định rõ độ chính xác, làm tròn, múi giờ, locale và chuẩn hóa. Ví dụ, so sánh số thực bằng dấu bằng tuyệt đối thường không phù hợp với phép tính có sai số biểu diễn; cần chọn sai số cho phép dựa trên yêu cầu nghiệp vụ và đặc tính phép tính. Với tiền tệ, phải xác định quy tắc làm tròn và đơn vị nhỏ nhất trước khi ghi expected.

**Môi trường tạo ra kết quả không ổn định.** Thời gian thực, số ngẫu nhiên, thứ tự xử lý đồng thời, dịch vụ bên ngoài hoặc dữ liệu dùng chung có thể khiến cùng một kiểm thử cho kết quả khác nhau giữa các lần chạy. Nên kiểm soát đồng hồ, seed, dữ liệu và phụ thuộc khi kiểm thử đơn vị; với hành vi của hệ thống bên ngoài, cần có kiểm thử tích hợp phù hợp và xác định rõ điều kiện môi trường.

**Snapshot hoặc golden file bị đóng băng quá lâu.** Lưu toàn bộ đầu ra chuẩn giúp so sánh cấu trúc phức tạp, nhưng snapshot cũ có thể chứa lỗi hoặc trở nên lỗi thời khi hợp đồng thay đổi. Khi cập nhật snapshot, cần xem xét diff và xác nhận thay đổi theo yêu cầu; không chấp nhận tự động chỉ vì kiểm thử đang đỏ.

## Khi không thể biết chính xác đầu ra: dùng oracle theo tính chất

Trong một số bài toán, việc tính trước đầu ra chính xác quá khó hoặc tốn kém. Có thể kiểm tra mối quan hệ giữa các lần chạy, được gọi là kiểm thử dựa trên quan hệ biến đổi (*metamorphic testing*). Thay vì hỏi “đầu ra chính xác của đầu vào này là gì?”, ta hỏi “nếu đầu vào thay đổi theo cách đã biết, kết quả phải thay đổi hoặc giữ nguyên như thế nào?”.

Ví dụ, với hàm sắp xếp tăng dần:

- Sắp xếp một danh sách đã sắp xếp lần nữa phải cho cùng kết quả (*idempotence*).
- Đảo thứ tự đầu vào không làm thay đổi dãy kết quả đã sắp xếp.
- Kết quả phải giữ nguyên số lần xuất hiện của từng phần tử.

Với lịch Gregory, trong miền năm dương được hỗ trợ, tính chất năm nhuận lặp lại theo chu kỳ `400` năm: nếu không vượt giới hạn kiểu dữ liệu, `isLeapYear(year)` phải bằng `isLeapYear(year + 400)`. Đây là một quan hệ bổ sung hữu ích, nhưng không thay thế các ví dụ kiểm tra trực tiếp quy tắc thế kỷ.

Một số cách xây dựng oracle theo tính chất:

| Cách tiếp cận | Cách xác định kết quả | Ví dụ |
|---|---|---|
| Kiểm tra bất biến | Kiểm tra điều kiện luôn phải đúng với đầu ra. | Danh sách sau sắp xếp có cùng số phần tử và cùng đa tập giá trị như đầu vào. |
| Metamorphic testing | So sánh kết quả trước và sau một phép biến đổi đầu vào đã biết. | Đảo đầu vào vẫn cho cùng kết quả sắp xếp tăng dần. |
| Differential testing | So sánh với một triển khai độc lập hoặc công cụ tham chiếu. | So sánh bộ phân tích cú pháp với một parser chuẩn đã được xác nhận. |
| Kiểm tra hợp đồng | Xác nhận tiền điều kiện, hậu điều kiện và bất biến. | Giao dịch thất bại không làm số dư giảm. |
| Đánh giá thủ công có tiêu chí | Người có chuyên môn đánh giá những khía cạnh khó tự động hóa. | Người dùng đánh giá mức dễ hiểu của thông báo lỗi. |

Oracle theo tính chất cũng có giới hạn. Một chương trình sai vẫn có thể thỏa mãn một bất biến quá yếu. Ví dụ, hàm sắp xếp luôn trả về danh sách rỗng thỏa điều kiện “kết quả được sắp tăng dần”, nhưng vi phạm điều kiện bảo toàn phần tử. Cần kết hợp nhiều tính chất và giữ một số ví dụ có đáp án chính xác ở những nơi có thể xác định.

Kiểm thử dựa trên thuộc tính (*property-based testing*) có thể tự sinh nhiều đầu vào để kiểm tra các tính chất đã định nghĩa. JUnit 5 hỗ trợ tổ chức kiểm thử và assertion; để sinh dữ liệu theo thuộc tính, nhóm có thể dùng thư viện bổ sung như jqwik. Dù thư viện tạo ra hàng nghìn trường hợp, chất lượng vẫn phụ thuộc vào oracle: thuộc tính phải đúng, đủ mạnh và phản ánh hợp đồng thực tế.

## Đánh giá chất lượng của một test oracle

Trước khi đưa một expected value hoặc quy tắc vào bộ kiểm thử, hãy xem xét các tiêu chí sau:

1. **Có nguồn gốc rõ ràng:** biết kết quả mong đợi đến từ yêu cầu, tiêu chuẩn, ví dụ được duyệt hay tính chất nào.
2. **Đúng thẩm quyền và phiên bản:** nguồn được người có trách nhiệm xác nhận và còn phù hợp với phiên bản hệ thống đang xây dựng.
3. **Độc lập:** cách tạo expected không tái sử dụng chính logic có nguy cơ sai trong mã được kiểm thử.
4. **Đủ chính xác:** quy định rõ ranh giới, đơn vị, độ chính xác, cách làm tròn, lỗi và các điều kiện đặc biệt.
5. **Có khả năng phân biệt lỗi:** nếu chương trình trả kết quả sai theo một cách quan trọng, kiểm thử có thể phát hiện.
6. **Ổn định và tái lập:** cùng điều kiện chạy cho kết quả nhất quán, hoặc biến thiên được kiểm soát và có tiêu chí đánh giá phù hợp.
7. **Dễ hiểu và bảo trì:** người khác có thể hiểu tại sao kết quả đó đúng và biết cần cập nhật ở đâu khi yêu cầu thay đổi.

Không phải mọi oracle đều cần một giá trị duy nhất. Với kết quả dạng khoảng, tập hợp hoặc cấu trúc phức tạp, tiêu chí phải diễn tả rõ phần nào được phép thay đổi và phần nào bắt buộc giữ nguyên. Ví dụ, nếu API không cam kết thứ tự phần tử, kiểm thử không nên phụ thuộc vào thứ tự tình cờ; nhưng vẫn cần xác nhận tập phần tử và số lần xuất hiện đúng.

## Quy trình chọn oracle trong vòng lặp TDD

1. **Xác định hành vi và miền đầu vào.** Viết rõ thành phần nhận dữ liệu gì, điều kiện nào được hỗ trợ và đầu ra nào có thể quan sát.
2. **Tìm nguồn quy tắc.** Đối chiếu yêu cầu, tiêu chí chấp nhận, tài liệu chuẩn hoặc chuyên gia nghiệp vụ. Làm rõ những điểm chưa được quyết định.
3. **Chọn kiểu oracle phù hợp.** Dùng expected value cho trường hợp có đáp án rõ; dùng bất biến, quan hệ biến đổi hoặc triển khai tham chiếu khi không thể tính trước toàn bộ kết quả.
4. **Chọn ví dụ đại diện.** Bao gồm trường hợp thông thường, ranh giới, dữ liệu không hợp lệ và các nhánh có rủi ro cao. Ghi rõ vì sao mỗi expected là đúng.
5. **Viết kiểm thử và xác nhận Red.** Kiểm tra rằng kiểm thử thất bại vì hành vi chưa được triển khai hoặc chưa đúng, chứ không phải vì oracle sai, dữ liệu không hợp lệ ngoài dự kiến hoặc thiết lập kiểm thử lỗi.
6. **Triển khai và refactor.** Làm cho kiểm thử đạt, sau đó cải thiện thiết kế và chạy lại bộ kiểm thử để bảo vệ hành vi.
7. **Rà soát oracle khi yêu cầu đổi.** Cập nhật expected và dữ liệu chuẩn sau khi thay đổi được xác nhận; xem xét tác động đến các kiểm thử phụ thuộc vào quy tắc đó.

Khi một kiểm thử thất bại, hãy kiểm tra cả hai phía: kết quả thực tế của chương trình và cơ sở của kết quả mong đợi. Một lỗi assertion không tự chứng minh mã sản phẩm sai; có thể kiểm thử đang dùng dữ liệu hoặc oracle không đúng. Ngược lại, sửa expected để kiểm thử xanh mà không xác nhận lại yêu cầu có thể che giấu hồi quy.

## Những sai lầm thường gặp

- **Dùng kết quả hiện tại làm chuẩn:** hành vi cũ có thể chứa lỗi. Chỉ dùng nó làm characterization test khi mục tiêu là ghi nhận hành vi hiện tại, và cần phân biệt rõ với hành vi đúng theo yêu cầu.
- **Tính expected bằng cùng thuật toán:** lỗi trong logic có thể xuất hiện ở cả mã sản phẩm và phần kiểm thử. Hãy dùng kết quả độc lập hoặc giá trị đã được xác nhận.
- **Chỉ kiểm tra một vài trường hợp thuận lợi:** bổ sung các nhánh, nhóm tương đương và giá trị sát biên theo quy tắc.
- **Chấp nhận snapshot mà không xem xét:** đọc diff, đánh giá tác động và xác nhận nguồn dữ liệu chuẩn trước khi cập nhật.
- **Dùng bất biến quá yếu:** kết hợp nhiều điều kiện để kiểm tra cả tính hợp lệ lẫn việc bảo toàn dữ liệu.
- **Nhầm số lượng kiểm thử với độ tin cậy:** nhiều kiểm thử cùng dựa trên một oracle sai vẫn tạo ra cảm giác an toàn giả. Chất lượng nguồn expected quan trọng hơn số lượng dòng kiểm thử.
- **Không cập nhật khi hợp đồng đổi:** expected cũ có thể khiến kiểm thử chống lại một thay đổi đã được phê duyệt. Cập nhật quy tắc và kiểm thử cùng nhau, có xác nhận của người sở hữu yêu cầu.

Test oracle giúp biến yêu cầu thành tiêu chí kiểm chứng được, nhưng bản thân oracle cũng cần được đánh giá. Ví dụ cụ thể giúp bắt đầu nhanh và làm rõ hành vi, còn quy tắc, tính chất, dữ liệu chuẩn và các phép kiểm tra độc lập giúp mở rộng phạm vi xác nhận. Trong TDD, một kiểm thử tốt không chỉ chạy được: nó phải có lý do đáng tin để khẳng định điều gì là đúng.
