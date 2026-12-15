# Chọn điểm thay đổi nhỏ và xác định hành vi cần bảo vệ

Áp dụng Test-Driven Development (TDD) vào một codebase đã tồn tại thường khó hơn bắt đầu với một thành phần mới. Mã có thể thiếu kiểm thử, nhiều trách nhiệm nằm chung một lớp, phụ thuộc được tạo trực tiếp và quy tắc nghiệp vụ chỉ được hiểu qua hành vi thực tế. Nếu thay đổi quá nhiều thứ cùng lúc, nhóm khó biết lỗi mới đến từ yêu cầu, từ refactor hay từ một hành vi cũ bị vô tình thay đổi.

Cách tiếp cận an toàn là chọn một điểm thay đổi nhỏ, xác định hành vi quan sát được cần giữ lại, rồi bổ sung kiểm thử trước khi sửa phần triển khai. Với hành vi chưa có tài liệu hoặc test, có thể dùng characterization test (kiểm thử đặc trưng) để ghi nhận cách hệ thống đang hoạt động. Khi đã hiểu điều gì là đúng theo nghiệp vụ, những kiểm thử đó trở thành lưới bảo vệ cho thay đổi tiếp theo.

Mục tiêu không phải kiểm thử mọi dòng mã trước khi làm việc. Mục tiêu là tìm một lát cắt đủ nhỏ để hiểu, có thể quan sát và có thể kiểm chứng độc lập; sau đó mở rộng từng bước.

## 1. Khảo sát codebase trước khi chọn điểm thay đổi

Trước khi chỉnh sửa, hãy hiểu đường đi của hành vi cần thay đổi. Bắt đầu từ yêu cầu hoặc lỗi được báo, lần theo điểm vào, các lời gọi chính và nơi tạo ra tác động quan sát được.

Một lượt khảo sát có thể trả lời các câu hỏi:

- Người dùng hoặc thành phần gọi kích hoạt hành vi qua API, controller, command hay job nào?
- Thành phần nào chứa quyết định nghiệp vụ cần thay đổi?
- Dữ liệu đi qua những đối tượng hoặc lớp nào trước khi tạo kết quả?
- Hành vi có đọc database, gọi HTTP, gửi message, đọc thời gian hoặc truy cập file không?
- Có test hiện hữu nào bao phủ luồng này? Chúng chạy nhanh hay cần khởi động nhiều hạ tầng?
- Những thành phần nào khác đang gọi API hoặc phụ thuộc vào kết quả này?
- Có hành vi cũ nào người dùng đang dựa vào dù chưa được ghi trong tài liệu?

Ưu tiên đọc các caller và test liên quan trực tiếp. Không cần đọc toàn bộ repository để thay đổi một nhánh nhỏ. Tìm bằng tên API, route, event hoặc thông báo lỗi; sau đó lần theo các đường gọi đủ để hiểu đầu vào, đầu ra và tác động.

### Lập bản đồ hành vi ngắn

Ghi lại luồng ở mức có ích cho thay đổi:

```text
Request / Event
      |
      v
Điểm vào (controller / handler)
      |
      v
Quy tắc nghiệp vụ cần thay đổi
      |
      +------> Repository / database
      |
      +------> Dịch vụ bên ngoài
      |
      v
Response / trạng thái / sự kiện
```

Sơ đồ không cần mô tả mọi lớp. Chỉ cần làm rõ nơi quyết định hành vi, phụ thuộc có thể gây tác động và kết quả mà test có thể quan sát.

## 2. Chọn điểm thay đổi nhỏ có ranh giới rõ

Một điểm thay đổi tốt thường có đầu vào, hành động và kết quả đủ rõ để kiểm tra. Hãy ưu tiên một quy tắc hoặc một nhánh nghiệp vụ, thay vì bắt đầu bằng việc viết lại cả lớp hay cả module.

Ví dụ, yêu cầu “hỗ trợ miễn phí giao hàng cho đơn đạt ngưỡng” có thể được chia thành:

1. Xác định nơi hiện tại tính phí giao hàng.
2. Ghi nhận hành vi hiện có cho đơn dưới ngưỡng và các phương thức giao hàng.
3. Xác nhận ngưỡng, đơn vị tiền và điều kiện miễn phí với nghiệp vụ.
4. Thêm một test cho đơn đạt ngưỡng.
5. Sửa đúng nhánh tính phí.
6. Chạy lại các test cho những trường hợp lân cận.

Đó là một lát cắt nhỏ: cùng một quy tắc, một vị trí quyết định và một tập kết quả có thể quan sát. Các thay đổi như thay framework, đổi schema database, đổi cấu trúc module và bổ sung nhiều loại khuyến mãi không nên gộp vào cùng lát cắt nếu không cần thiết.

### Dấu hiệu một điểm thay đổi quá lớn

- Cần sửa nhiều lớp không liên quan để hoàn thành một yêu cầu nhỏ.
- Test phải chuẩn bị nhiều hệ thống bên ngoài dù chỉ kiểm tra một quy tắc.
- Không thể mô tả thay đổi bằng một câu về hành vi.
- Khi test thất bại, có quá nhiều nơi có thể là nguyên nhân.
- Một pull request chứa đồng thời đổi hành vi, đổi kiến trúc và đổi công nghệ lưu trữ.

Khi gặp các dấu hiệu này, hãy chia công việc thành các lát cắt. Có thể cần một bước chuẩn bị nhỏ để tạo seam kiểm thử, nhưng bước đó cũng nên có mục tiêu và được xác nhận riêng.

## 3. Xác định hành vi nào cần bảo vệ

Trước khi viết test, phân biệt ba loại hành vi:

1. **Hành vi đã được xác nhận là đúng:** cần tiếp tục hoạt động sau thay đổi.
2. **Hành vi hiện đang xảy ra nhưng chưa rõ đúng hay sai:** cần tìm hiểu hoặc hỏi chủ sở hữu nghiệp vụ trước khi biến nó thành hợp đồng.
3. **Hành vi mới hoặc hành vi cần sửa:** cần test thể hiện kết quả mong muốn; test này có thể Red trước khi triển khai.

Không phải mọi hành vi hiện tại đều nên được giữ nguyên. Codebase có thể chứa bug đã tồn tại lâu. Nếu ghi nhận một bug như hành vi chuẩn mà không xem xét, test sẽ khóa chặt lỗi và khiến việc sửa đúng trở nên khó khăn.

Hãy viết hành vi theo góc nhìn của người gọi hoặc người dùng:

- Với đầu vào hợp lệ, kết quả hoặc trạng thái nào được trả về?
- Với đầu vào không hợp lệ, thao tác bị từ chối như thế nào?
- Khi phụ thuộc không sẵn sàng, hệ thống phản hồi hoặc phục hồi ra sao?
- Tác động nào phải xảy ra đúng một lần, chẳng hạn ghi đơn hàng hoặc phát sự kiện?
- Tác động nào tuyệt đối không được xảy ra khi điều kiện không thỏa mãn?

Một câu mô tả tốt có thể là: “Khi đơn hàng có giá trị từ 500.000 VND trở lên, phí giao hàng tiêu chuẩn bằng 0; các đơn dưới ngưỡng vẫn dùng biểu phí hiện tại.” Câu này xác định điều kiện mới và hành vi cũ cần giữ.

## 4. Dùng characterization test để ghi nhận hành vi hiện hữu

Characterization test được viết để ghi lại hành vi quan sát được của một thành phần hiện có, nhất là khi chưa có đặc tả đầy đủ. Test giúp tạo một đường cơ sở (baseline) trước khi thay đổi.

Ví dụ, một bộ tính phí cũ đang có hành vi:

```java
import java.math.BigDecimal;

final class LegacyShippingFee {
    BigDecimal calculate(BigDecimal subtotal, boolean express) {
        if (subtotal.compareTo(new BigDecimal("500000")) >= 0) {
            return BigDecimal.ZERO;
        }
        return express
            ? new BigDecimal("40000")
            : new BigDecimal("20000");
    }
}
```

Trước khi thêm quy tắc mới, có thể ghi nhận các trường hợp hiện hữu:

```java
import java.math.BigDecimal;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class LegacyShippingFeeTest {
    private final LegacyShippingFee fee = new LegacyShippingFee();

    @Test
    void chargesStandardFeeBelowThreshold() {
        assertEquals(new BigDecimal("20000"),
            fee.calculate(new BigDecimal("100000"), false));
    }

    @Test
    void chargesExpressFeeBelowThreshold() {
        assertEquals(new BigDecimal("40000"),
            fee.calculate(new BigDecimal("100000"), true));
    }

    @Test
    void waivesFeeAtThreshold() {
        assertEquals(BigDecimal.ZERO,
            fee.calculate(new BigDecimal("500000"), false));
    }
}
```

Các test trên đóng băng ba hành vi đang quan sát: phí tiêu chuẩn dưới ngưỡng, phí nhanh dưới ngưỡng và miễn phí tại ngưỡng. Trước khi xem chúng là hợp đồng, hãy xác nhận với nghiệp vụ rằng đây là hành vi đúng. Nếu phát hiện một trường hợp cũ là bug, không nên giữ bug chỉ để test xanh; hãy ghi rõ quyết định sửa và tạo test cho hành vi mong muốn.

### Characterization test khác regression test như thế nào?

- Characterization test mô tả điều code hiện tại thực sự làm, thường dùng khi hiểu biết hoặc tài liệu còn thiếu.
- Regression test bảo vệ một hành vi đã được xác nhận, đặc biệt là hành vi từng bị lỗi hoặc có nguy cơ bị phá vỡ.
- Test cho yêu cầu mới mô tả kết quả đúng cần đạt; trước khi triển khai, test này thường thất bại.

Một characterization test có thể trở thành regression test sau khi hành vi được xác nhận là đúng và nhóm quyết định bảo vệ nó lâu dài.

## 5. Không biến mọi hành vi hiện tại thành đặc tả

Một test có thể chạy xanh nhưng vẫn ghi nhận điều không mong muốn. Ví dụ, hệ thống hiện tính miễn phí giao hàng cho đơn 499.999 VND do dùng nhầm điều kiện `subtotal >= 499999`. Nếu yêu cầu chính thức quy định ngưỡng 500.000 VND, việc viết characterization test cho 499.999 rồi giữ nguyên kết quả miễn phí sẽ bảo vệ bug.

Khi hiện trạng và yêu cầu khác nhau:

1. Ghi rõ actual behavior bằng một test tạm thời hoặc bằng bằng chứng tái hiện.
2. Xác minh expected behavior với chủ sở hữu nghiệp vụ, tài liệu hoặc quyết định đã được phê duyệt.
3. Viết test cho expected behavior, chấp nhận test Red nếu mã hiện tại sai.
4. Giữ các test khác để bảo vệ phần hành vi không thay đổi.
5. Sửa mã và xác nhận cả test mới lẫn regression test đều xanh.

Nếu chưa thể xác định expected behavior, hãy ghi nhận câu hỏi thay vì tự chọn một kết quả. Một test không nên biến phỏng đoán thành hợp đồng dài hạn.

## 6. Viết test từ bên ngoài vào trong

Với code cũ, bắt đầu từ API công khai hoặc điểm vào mà caller thực sự sử dụng. Test nên xác nhận điều người gọi quan sát được thay vì cấu trúc private bên trong.

Một trình tự hữu ích:

1. Tạo đầu vào giống tình huống thực tế.
2. Gọi API công khai hoặc handler ở ranh giới phù hợp.
3. Kiểm tra giá trị trả về, trạng thái, dữ liệu được lưu hoặc sự kiện được phát.
4. Chỉ kiểm tra tương tác với phụ thuộc khi tương tác đó là một phần của hợp đồng.

Ví dụ, nếu `LegacyShippingFee` được gọi từ `CheckoutService`, một unit test cho policy có thể kiểm tra công thức trực tiếp; một test cho use case có thể xác nhận tổng tiền và phí được đưa vào đơn hàng. Không cần kiểm tra phương thức private `getFreeShippingFlag()` nếu kết quả nghiệp vụ đã thể hiện rõ.

### Khi API công khai quá khó sử dụng trong test

Đôi khi constructor cần kết nối database hoặc khởi động framework. Đó là dấu hiệu thành phần đang kết hợp logic với hạ tầng. Có thể tạo một seam nhỏ:

- Truyền repository hoặc client qua constructor.
- Đưa thời gian vào qua `Clock`.
- Tách phép tính thuần thành một policy hoặc hàm có thể gọi trực tiếp.
- Bao bọc static API khó thay thế bằng một adapter nhỏ.

Không cần tái thiết kế toàn bộ ứng dụng. Tạo đúng điểm thay thế đủ để kiểm tra hành vi đang thay đổi, rồi đánh giá tiếp sau khi có test bảo vệ.

## 7. Cô lập phụ thuộc mà vẫn giữ test có ý nghĩa

Nếu điểm thay đổi gọi repository, cổng thanh toán hoặc dịch vụ HTTP, dùng test double để kiểm soát phản hồi và quan sát tác động. Chọn loại double theo mục tiêu:

- Stub trả dữ liệu định trước để kiểm tra một nhánh.
- Fake cung cấp triển khai nhỏ có thể hoạt động, ví dụ repository trong bộ nhớ.
- Mock hoặc spy ghi nhận tương tác khi lời gọi đó là một phần của hợp đồng.

Ví dụ, test use case chỉ cần xác nhận phí giao hàng được tính và lưu cùng đơn hàng có thể dùng fake repository. Không cần khởi động database thật cho phép tính. Nếu thay đổi liên quan đến SQL, transaction hoặc mapping, hãy thêm integration test riêng cho adapter đó.

Tránh mock mọi phương thức nội bộ. Một test có quá nhiều kỳ vọng về thứ tự gọi có thể thất bại khi refactor dù hành vi người dùng không đổi. Hãy ưu tiên kiểm tra kết quả và trạng thái có ý nghĩa.

## 8. Tạo baseline trước khi sửa

Khi đã có một hoặc vài test đại diện, chạy chúng trên code hiện tại và ghi nhận kết quả. Nếu suite hiện có không xanh, phân loại lỗi trước khi bắt đầu:

- Lỗi đã tồn tại trước thay đổi.
- Lỗi môi trường hoặc cấu hình test.
- Test không ổn định hoặc phụ thuộc thứ tự.
- Test mới mô tả hành vi chưa được triển khai.

Baseline giúp phân biệt regression do thay đổi hiện tại với lỗi có sẵn. Không nên quy mọi test đỏ sau commit cho phần vừa sửa nếu chưa xác định trạng thái ban đầu.

Nếu không thể chạy toàn bộ suite nhanh, chọn nhóm test liên quan trước, sau đó chạy phạm vi rộng hơn ở thời điểm phù hợp. Ghi nhận lệnh chạy và nhóm test trong pull request hoặc log công việc nếu quy trình nhóm yêu cầu.

## 9. Chia thay đổi thành lát cắt nhỏ có thể kiểm chứng

Một yêu cầu thường có nhiều quy tắc. Chia theo hành vi quan sát được giúp mỗi vòng TDD có một mục tiêu.

Ví dụ thêm miễn phí giao hàng theo ngưỡng:

| Lát cắt | Test cần có | Thay đổi tối thiểu |
|---|---|---|
| 1. Giữ biểu phí hiện tại | Phí tiêu chuẩn và phí nhanh dưới ngưỡng | Chưa đổi logic, ghi nhận baseline |
| 2. Miễn phí tại ngưỡng | Đơn đúng ngưỡng có phí 0 | Bổ sung điều kiện ngưỡng |
| 3. Giữ hành vi dưới ngưỡng | Đơn ngay dưới ngưỡng vẫn theo biểu phí | Điều chỉnh ranh giới nếu cần |
| 4. Kiểm tra giá trị biên | Giá trị 0, âm hoặc null theo hợp đồng | Thêm validation nếu yêu cầu quy định |
| 5. Tích hợp vào đơn hàng | Tổng tiền và phí lưu đúng | Cập nhật use case hoặc adapter liên quan |

Mỗi lát cắt nên có một test thất bại vì đúng lý do, một thay đổi nhỏ để đạt Green và một lần chạy regression test. Khi một lát cắt yêu cầu sửa quá nhiều thành phần, hãy xem xét tạo seam hoặc chia nhỏ thêm.

## 10. Bảo vệ các hành vi lân cận và trường hợp biên

Một thay đổi ở điều kiện có thể làm thay đổi nhánh liền kề. Nếu sửa ngưỡng từ 500.000 xuống 400.000, test cho đơn 100.000 vẫn xanh nhưng test tại 450.000 sẽ phát hiện phạm vi miễn phí đã thay đổi.

Với một ngưỡng số, thường nên kiểm tra:

- Giá trị ngay dưới ngưỡng.
- Giá trị đúng bằng ngưỡng.
- Giá trị ngay trên ngưỡng.

Với trạng thái, kiểm tra trạng thái ban đầu, trạng thái chuyển tiếp hợp lệ và chuyển tiếp bị từ chối. Với danh sách, kiểm tra rỗng, một phần tử, nhiều phần tử và phần tử trùng nếu nghiệp vụ quan tâm. Với thời gian, kiểm tra trước, đúng thời điểm và sau thời điểm.

Không cần kiểm tra mọi tổ hợp có thể có. Chọn các giá trị đại diện cho nhánh, ranh giới và rủi ro của thay đổi.

## 11. Dùng JUnit 5 để ghi nhận hành vi hiện hữu và mới

Với các trường hợp cùng cấu trúc, `@ParameterizedTest` giúp tránh lặp mà vẫn hiển thị từng giá trị trong báo cáo:

```java
import java.math.BigDecimal;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingThresholdTest {
    private final LegacyShippingFee fee = new LegacyShippingFee();

    @ParameterizedTest
    @CsvSource({
        "499999, 20000",
        "500000, 0",
        "500001, 0"
    })
    void protectsStandardShippingBehaviorAtThreshold(
            String subtotal, String expectedFee) {
        assertEquals(new BigDecimal(expectedFee),
            fee.calculate(new BigDecimal(subtotal), false));
    }
}
```

Test tham số trên mô tả hành vi hiện tại theo ngưỡng. Trước khi giữ lâu dài, cần xác nhận chính sách nghiệp vụ. Nếu giá trị 499.999 hiện đang được miễn phí do bug, hãy viết test mong đợi 20.000 và để test thất bại cho đến khi sửa đúng.

Đối với hành vi mới, hãy thêm một test có tên như `waivesStandardShippingForEligibleMemberOrder`. Phần Arrange tạo một đơn dưới ngưỡng và một khách hàng đủ điều kiện thành viên; phần Act gọi API công khai tính phí; phần Assert xác nhận phí bằng 0. Nếu API hiện tại chưa nhận thông tin thành viên, hãy quyết định chữ ký mong muốn từ góc nhìn caller, tạo chữ ký tối thiểu để test biên dịch rồi chạy test để xác nhận hành vi còn thiếu. Không giữ một phương thức test chỉ có chú thích hoặc không có assertion trong suite vì nó không bảo vệ hành vi.

## 12. Khi code cũ không có seam kiểm thử

Một số lớp cũ tạo phụ thuộc trực tiếp bên trong:

```java
class LegacyOrderService {
    Order submit(OrderRequest request) {
        var repository = new JdbcOrderRepository(Database.connect());
        var now = System.currentTimeMillis();
        // Xác thực, tính toán và lưu đơn hàng trong cùng phương thức.
        return repository.save(map(request, now));
    }
}
```

Test trực tiếp phương thức này có thể buộc phải kết nối database thật và phụ thuộc thời gian hiện tại. Không nên lập tức viết lại toàn lớp. Có thể tiến hành theo các bước:

1. Xác định hành vi công khai cần bảo vệ bằng một integration test nhỏ nếu chưa có seam.
2. Tách phần tính toán thuần hoặc mapping ra một phương thức/class có thể gọi trực tiếp.
3. Truyền repository và `Clock` qua constructor hoặc một factory ở điểm khởi tạo.
4. Giữ API của caller ổn định trong lần thay đổi đầu nếu có thể.
5. Thêm unit test cho logic đã tách và giữ integration test cho việc lưu dữ liệu.

Đây là cách tạo seam kiểm thử từng bước. Seam nên phục vụ một nhu cầu cụ thể, không phải lý do để dựng thêm nhiều interface không có ranh giới thực.

## 13. Cẩn thận với snapshot và golden master

Khi hệ thống trả về cấu trúc lớn hoặc định dạng phức tạp, snapshot/golden master test có thể ghi lại đầu ra hiện tại rồi so sánh ở các lần chạy sau. Cách này hữu ích khi chưa hiểu hết cấu trúc, ví dụ đầu ra báo cáo hoặc định dạng legacy.

Tuy nhiên, snapshot có thể khóa cả những chi tiết không thuộc hợp đồng:

- Timestamp thay đổi theo thời gian.
- ID ngẫu nhiên hoặc thứ tự không ổn định.
- Metadata nội bộ không ảnh hưởng đến người dùng.
- Khoảng trắng hoặc thứ tự thuộc tính không có ý nghĩa.
- Dữ liệu nhạy cảm vô tình được ghi vào file snapshot.

Trước khi chấp nhận snapshot, chuẩn hóa giá trị không ổn định, loại bỏ dữ liệu nhạy cảm và xem xét diff bằng mắt. Với quy tắc nghiệp vụ quan trọng, assertion cụ thể thường giải thích mục đích tốt hơn một file snapshot lớn.

## 14. Khi nào nên refactor trước và khi nào nên viết test trước?

Ưu tiên viết test ở ranh giới hiện có trước khi thay đổi cấu trúc nếu có thể gọi và quan sát hành vi an toàn. Nếu không thể tạo test vì phụ thuộc bị gắn cứng, có thể cần một bước refactor nhỏ để tạo seam.

Một trình tự thực tế:

1. Tìm API hiện có có thể gọi mà không thay đổi production code.
2. Nếu có, viết characterization test và xác nhận baseline.
3. Nếu không, tạo seam nhỏ nhất để quan sát hành vi hoặc thay phụ thuộc.
4. Kiểm tra seam bằng test phù hợp hoặc integration test hiện hữu.
5. Viết test cho hành vi mới.
6. Thay đổi logic theo từng bước và chạy lại các test bảo vệ.

Khi refactor trước test, hãy giữ thay đổi cấu trúc nhỏ và không đồng thời thêm nhiều quy tắc nghiệp vụ. Nếu có thể, chia commit: một commit tạo seam, một commit bổ sung test, một commit thay đổi hành vi. Điều đó giúp reviewer hiểu thay đổi nào chỉ sắp xếp cấu trúc và thay đổi nào tác động kết quả.

## 15. Quy trình thực hành cho một thay đổi trong codebase hiện có

Có thể dùng quy trình sau cho mỗi yêu cầu:

1. **Đọc yêu cầu và caller:** xác định điểm vào, thành phần quyết định và kết quả quan sát được.
2. **Chọn một lát cắt nhỏ:** mô tả hành vi bằng một câu và giới hạn phạm vi file/thành phần cần thay đổi.
3. **Lập test list:** ghi hành vi đã xác nhận, hành vi chưa rõ, hành vi mới và trường hợp biên.
4. **Chạy baseline:** chạy test hiện có liên quan để biết trạng thái ban đầu.
5. **Viết characterization test:** ghi lại hành vi hiện tại đã được xác nhận nếu chưa có bảo vệ.
6. **Viết test cho yêu cầu mới:** xác nhận test Red vì hành vi chưa được đáp ứng.
7. **Green:** triển khai thay đổi tối thiểu.
8. **Chạy regression test:** kiểm tra hành vi lân cận và các caller quan trọng.
9. **Refactor:** cải thiện tên, trách nhiệm hoặc seam khi có lợi ích cụ thể; chạy lại test sau mỗi bước.
10. **Mở rộng kiểm thử:** chạy suite rộng hơn hoặc integration test khi thay đổi chạm database, mạng hay cấu hình.

Nếu test thất bại, phân loại nguyên nhân trước khi sửa: bug mới, hành vi cũ bị đổi, giả định test sai, fixture không ổn định hay môi trường lỗi. Không xóa hoặc nới assertion chỉ để làm pipeline xanh.

## 16. Checklist chọn điểm thay đổi và hành vi cần bảo vệ

| Câu hỏi | Dấu hiệu đạt |
|---|---|
| Đã hiểu điểm vào và caller liên quan chưa? | Biết ai gọi, truyền gì và quan sát kết quả nào |
| Điểm thay đổi có đủ nhỏ không? | Một quy tắc hoặc nhánh có thể mô tả ngắn gọn |
| Hành vi hiện tại đã được phân loại chưa? | Biết điều gì đúng, điều gì chưa rõ và điều gì là bug |
| Expected behavior có căn cứ không? | Có yêu cầu hoặc xác nhận nghiệp vụ, không dựa vào phỏng đoán |
| Test bảo vệ đúng hợp đồng chưa? | Kiểm tra kết quả/tác động quan sát được |
| Baseline có được ghi nhận không? | Biết test nào đã xanh/đỏ trước thay đổi |
| Phụ thuộc có được cô lập hợp lý không? | Fake/stub hoặc seam chỉ ở ranh giới cần thiết |
| Trường hợp lân cận đã được xét chưa? | Có test cho nhánh và giá trị biên liên quan |
| Thay đổi có thể chia nhỏ hơn không? | Mỗi lát cắt có mục tiêu và bằng chứng riêng |

TDD trong codebase hiện có bắt đầu bằng việc hiểu và bảo vệ một hành vi nhỏ. Chọn đúng điểm thay đổi giúp test phản hồi nhanh; phân biệt hiện trạng với hành vi mong muốn tránh khóa chặt bug; characterization và regression test tạo bằng chứng để sửa mã an toàn. Khi mỗi lát cắt được kiểm chứng riêng, nhóm có thể cải tiến hệ thống dần dần mà không phải viết lại mọi thứ trước khi nhận được giá trị.
