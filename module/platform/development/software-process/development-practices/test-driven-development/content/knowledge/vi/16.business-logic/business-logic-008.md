# Kiểm thử hồi quy khi quy tắc nghiệp vụ được bổ sung hoặc thay đổi

Quy tắc nghiệp vụ hiếm khi đứng yên. Một chính sách giá có thể thêm hạng khách hàng mới, điều kiện vận chuyển có thể thay đổi theo khu vực, hoặc quy trình phê duyệt có thể bổ sung một bước kiểm tra. Mỗi thay đổi đều có thể ảnh hưởng đến hành vi cũ ở những trường hợp không được nhắc đến trong yêu cầu mới.

**Kiểm thử hồi quy (regression testing)** xác nhận rằng những hành vi đã được bảo vệ trước đó vẫn hoạt động đúng sau khi phần mềm thay đổi. Khi quy tắc nghiệp vụ thay đổi, kiểm thử hồi quy cần làm rõ hai nhóm: hành vi được yêu cầu thay đổi và hành vi phải tiếp tục được giữ nguyên. Trong Test-Driven Development (TDD), ta thể hiện các kỳ vọng đó bằng test trước khi triển khai thay đổi, quan sát test thất bại đúng lý do, rồi làm cho chúng xanh theo chu trình Red–Green–Refactor.

## 1. Vì sao thay đổi một quy tắc có thể làm hỏng hành vi khác?

Một quy tắc nghiệp vụ thường được dùng ở nhiều luồng. Thay đổi điều kiện miễn phí vận chuyển có thể ảnh hưởng đến trang giỏ hàng, bước thanh toán, email xác nhận và báo cáo doanh thu. Sửa một phép tính giá có thể làm thay đổi số tiền thu, số tiền hoàn và dữ liệu hiển thị cho khách hàng.

Các rủi ro thường gặp gồm:

- **Điều kiện mới làm thay đổi nhánh cũ:** thêm ngoại lệ cho thành viên có thể vô tình áp dụng ngoại lệ đó cho khách vãng lai.
- **Ranh giới bị đổi sai:** thay `>=` bằng `>` khiến giá trị đúng bằng ngưỡng bị xử lý khác.
- **Thứ tự áp dụng quy tắc không đúng:** giảm giá được áp dụng trước hoặc sau thuế, phí hay giới hạn theo hợp đồng không đúng đặc tả.
- **Một luồng khác dùng chung logic:** thay đổi trong service dùng chung có thể ảnh hưởng đến API, tác vụ nền hoặc giao diện quản trị.
- **Dữ liệu cũ không còn phù hợp:** thay đổi trạng thái, cấu hình hoặc cách lưu quy tắc có thể làm bản ghi đã tồn tại được diễn giải sai.
- **Tác dụng phụ không nhất quán:** hệ thống tính đúng kết quả mới nhưng vẫn gửi thông báo, ghi sổ hoặc cập nhật tồn kho theo luồng cũ.

Vì vậy, test cho yêu cầu mới là cần thiết nhưng chưa đủ. Cần xác định các hành vi lân cận có thể bị ảnh hưởng và giữ chúng trong bộ kiểm thử hồi quy.

## 2. Phân biệt hành vi thay đổi và hành vi phải giữ nguyên

Trước khi sửa mã, hãy diễn đạt yêu cầu mới thành các quy tắc có thể quan sát. Với mỗi quy tắc, ghi rõ:

1. **Điều kiện áp dụng:** loại khách hàng, trạng thái, khu vực, thời điểm hoặc giá trị đầu vào nào làm quy tắc có hiệu lực.
2. **Kết quả mong đợi:** kết quả trả về, số tiền, trạng thái hoặc tác động cần xảy ra.
3. **Phạm vi thay đổi:** những trường hợp nào có kết quả mới theo yêu cầu.
4. **Phạm vi giữ nguyên:** những trường hợp cũ nào không thuộc thay đổi và phải tiếp tục hoạt động như trước.
5. **Ranh giới và ngoại lệ:** giá trị tại ngưỡng, ngay dưới/ngay trên ngưỡng, dữ liệu thiếu và các trường hợp bị loại trừ.

Không nên mặc định mọi hành vi hiện có đều đúng. Nếu kiểm thử cũ ghi nhận một lỗi đã được xác nhận, yêu cầu mới có thể cần sửa cả hành vi đó. Hãy cập nhật kỳ vọng có chủ đích và ghi rõ lý do; không giữ lại lỗi chỉ vì test cũ từng mong đợi kết quả sai.

## 3. Ví dụ: bổ sung ngưỡng miễn phí vận chuyển cho thành viên

Giả sử chính sách ban đầu là:

- Đơn hàng giao trong nước được miễn phí vận chuyển khi tổng tiền từ 500.000 đồng trở lên.
- Đơn hàng giao quốc tế không được miễn phí vận chuyển.

Yêu cầu mới bổ sung ưu đãi cho thành viên: thành viên được miễn phí vận chuyển trong nước khi tổng tiền từ 300.000 đồng trở lên. Khách vãng lai vẫn áp dụng ngưỡng cũ là 500.000 đồng; giao quốc tế vẫn không được miễn phí.

Điểm quan trọng là ưu đãi mới chỉ áp dụng cho thành viên. Các test cho khách vãng lai và giao quốc tế là kiểm thử hồi quy: chúng xác nhận quy tắc cũ tiếp tục có hiệu lực.

### Lập bảng quyết định

| Loại khách hàng | Điểm đến | Tổng tiền | Miễn phí vận chuyển? | Vai trò kiểm thử |
|---|---|---:|---|---|
| Thành viên | Trong nước | 300.000 | Có | Biên dưới mới, được bao gồm |
| Thành viên | Trong nước | 299.999 | Không | Ngay dưới biên mới |
| Thành viên | Trong nước | 500.000 | Có | Hành vi cũ vẫn hợp lệ với thành viên |
| Khách vãng lai | Trong nước | 500.000 | Có | Hành vi cũ phải giữ nguyên |
| Khách vãng lai | Trong nước | 499.999 | Không | Biên cũ vẫn được giữ |
| Thành viên | Quốc tế | 500.000 | Không | Ngoại lệ địa lý vẫn có hiệu lực |
| Khách vãng lai | Quốc tế | 500.000 | Không | Ngoại lệ địa lý vẫn có hiệu lực |

Bảng này giúp nhìn thấy cả thay đổi mới và các điều kiện không được thay đổi. Có thể bổ sung trường hợp ở các ngưỡng khác hoặc dữ liệu không hợp lệ nếu chúng nằm trong hợp đồng của chức năng.

### Viết test JUnit 5 trước khi sửa mã

Giả sử ứng dụng có các kiểu dữ liệu sau:

```java
enum CustomerType {
    MEMBER,
    GUEST
}

enum Destination {
    DOMESTIC,
    INTERNATIONAL
}
```

Test tham số hóa mô tả các trường hợp trong bảng:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class ShippingPolicyTest {
    private final ShippingPolicy policy = new ShippingPolicy();

    @ParameterizedTest(name = "{0}, {1}, total {2}: free shipping = {3}")
    @CsvSource({
            "MEMBER, DOMESTIC, 300000, true",
            "MEMBER, DOMESTIC, 299999, false",
            "MEMBER, DOMESTIC, 500000, true",
            "GUEST, DOMESTIC, 500000, true",
            "GUEST, DOMESTIC, 499999, false",
            "MEMBER, INTERNATIONAL, 500000, false",
            "GUEST, INTERNATIONAL, 500000, false"
    })
    void appliesShippingRules(
            CustomerType customerType,
            Destination destination,
            long total,
            boolean expected) {
        assertEquals(
                expected,
                policy.hasFreeShipping(customerType, destination, total));
    }
}
```

Trước khi cập nhật triển khai, test cho thành viên ở ngưỡng 300.000 đồng sẽ thất bại vì mã cũ chưa có ngưỡng riêng. Các test khách vãng lai và giao quốc tế cho biết thay đổi không được làm hỏng quy tắc hiện tại. Trong vòng Red, hãy xác nhận test thất bại vì kết quả nghiệp vụ chưa đúng, không phải do lỗi cấu hình JUnit hoặc dữ liệu test.

### Triển khai thay đổi tối thiểu

Một cách triển khai đơn giản cho chính sách mới:

```java
final class ShippingPolicy {
    private static final long MEMBER_THRESHOLD = 300_000L;
    private static final long GUEST_THRESHOLD = 500_000L;

    boolean hasFreeShipping(
            CustomerType customerType,
            Destination destination,
            long total) {
        if (destination != Destination.DOMESTIC) {
            return false;
        }

        long threshold = customerType == CustomerType.MEMBER
                ? MEMBER_THRESHOLD
                : GUEST_THRESHOLD;

        return total >= threshold;
    }
}
```

Khi các test chuyển xanh, có thể refactor tên hoặc cách tổ chức chính sách nếu cần. Chạy lại toàn bộ test sau refactor để xác nhận hành vi mới và cũ đều được giữ nguyên. Trong dự án thật, ngưỡng có thể đến từ cấu hình hoặc chính sách theo vùng; khi đó cần kiểm thử cả cách nạp cấu hình và adapter liên quan.

## 4. Xây dựng bộ kiểm thử hồi quy có chủ đích

Không cần chạy mọi test case có thể tưởng tượng. Hãy xác định phạm vi ảnh hưởng theo cách mã và quy tắc được sử dụng:

- **Test trực tiếp cho quy tắc thay đổi:** xác minh nhánh mới, điều kiện áp dụng và kết quả mới.
- **Test ranh giới:** kiểm tra giá trị ngay dưới, tại và ngay trên ngưỡng hoặc thời điểm có hiệu lực.
- **Test cho lớp không thay đổi:** xác minh khách hàng, trạng thái, khu vực hoặc loại giao dịch vẫn theo quy tắc cũ.
- **Test tương tác giữa điều kiện:** kiểm tra các tổ hợp quan trọng khi hai hay nhiều điều kiện cùng quyết định kết quả.
- **Test cho tác dụng phụ:** xác minh lưu dữ liệu, phát sinh thanh toán, gửi thông báo hoặc cập nhật trạng thái chỉ xảy ra trong trường hợp phù hợp.
- **Test tích hợp ở ranh giới bị ảnh hưởng:** xác nhận cấu hình, truy vấn, API hoặc serialization vẫn tương thích.

Một test case nên có tên nêu tình huống, đầu vào có ý nghĩa và kết quả mong đợi. Với nhiều dữ liệu tương tự, JUnit 5 `@ParameterizedTest` cùng `@CsvSource` hoặc `@MethodSource` giúp trình bày bộ trường hợp nhất quán. Với các luồng có nhiều bước hoặc tác dụng phụ, test riêng có thể dễ đọc hơn một bảng dữ liệu quá rộng.

## 5. Quy trình xử lý thay đổi theo TDD

Có thể áp dụng quy trình sau mỗi khi một quy tắc nghiệp vụ được bổ sung hoặc sửa:

1. **Xác nhận yêu cầu.** Làm rõ quy tắc mới, điều kiện áp dụng, ngày hiệu lực, ngoại lệ và cách xử lý dữ liệu cũ.
2. **Tìm nơi sử dụng quy tắc.** Xác định các use case, API, tác vụ nền, báo cáo hoặc adapter đang gọi logic liên quan.
3. **Ghi nhận hành vi hiện tại.** Dùng test hiện có hoặc characterization test để mô tả hành vi quan trọng trước khi thay đổi. Nếu phát hiện hành vi sai, xác nhận đó là lỗi cần sửa thay vì coi nó là hợp đồng.
4. **Lập bảng trường hợp.** Chia lớp tương đương, chọn giá trị biên và ghi rõ test nào xác minh hành vi mới, test nào bảo vệ hành vi cũ.
5. **Viết test mới trước.** Chọn một lát hành vi nhỏ, chạy test và xác nhận nó thất bại vì đúng lý do.
6. **Triển khai tối thiểu.** Sửa logic để test mới xanh mà không làm thay đổi những quy tắc ngoài phạm vi.
7. **Refactor và chạy lại.** Cải thiện thiết kế, sau đó chạy lại test tập trung, test của thành phần liên quan và bộ regression phù hợp.
8. **Kiểm tra các ranh giới.** Chạy test tích hợp hoặc contract test nếu thay đổi ảnh hưởng dữ liệu, cấu hình, giao tiếp hoặc tác dụng phụ.
9. **Rà soát kết quả.** Đảm bảo test mới mô tả yêu cầu hiện tại, test cũ vẫn có ý nghĩa và không có kỳ vọng nào bị cập nhật chỉ để làm test xanh.

## 6. Characterization test và regression test

Hai loại test này có thể hỗ trợ nhau nhưng phục vụ mục tiêu khác nhau:

| Loại test | Mục tiêu | Khi sử dụng |
|---|---|---|
| Characterization test | Ghi lại điều hệ thống hiện tại thực sự làm | Khi tiếp cận mã cũ, tài liệu chưa đầy đủ hoặc cần thay đổi cấu trúc an toàn |
| Regression test | Bảo vệ hành vi đã được xác định là đúng trước lỗi tái xuất hiện | Sau khi sửa lỗi hoặc thay đổi quy tắc nghiệp vụ |

Characterization test ban đầu có thể ghi nhận cả hành vi đúng lẫn lỗi hiện có. Sau khi hiểu yêu cầu, hãy quyết định hành vi nào cần giữ và hành vi nào cần thay đổi. Regression test cuối cùng nên khẳng định hợp đồng mong muốn, không đơn thuần đóng băng mọi thứ mà phiên bản cũ từng làm.

Ví dụ, nếu hệ thống cũ tính miễn phí vận chuyển cho đơn hàng 499.999 đồng do lỗi làm tròn, không nên giữ kỳ vọng đó chỉ vì characterization test đã ghi nhận. Khi yêu cầu xác nhận ngưỡng là 500.000 đồng, hãy sửa test thành regression test thể hiện đúng quy tắc.

## 7. Kiểm thử dữ liệu và tương thích khi quy tắc đổi

Một số thay đổi không chỉ ảnh hưởng đến phép tính trong bộ nhớ mà còn tác động đến dữ liệu đã lưu:

- **Cấu hình chính sách:** nếu ngưỡng hoặc tỷ lệ được chuyển từ mã nguồn sang cấu hình, kiểm tra giá trị mặc định, cấu hình thiếu, sai định dạng và cách triển khai nạp cấu hình.
- **Dữ liệu lịch sử:** xác định giao dịch đã tạo trước ngày hiệu lực được xử lý theo quy tắc cũ hay mới. Không tự áp dụng quy tắc mới lên dữ liệu cũ nếu yêu cầu không quy định như vậy.
- **Phiên bản API:** khi thêm trường hoặc thay đổi giá trị enum, xem xét consumer cũ có thể đọc dữ liệu mới hay không.
- **Làm tròn và đơn vị:** thay đổi cách tính tiền, thuế hoặc tỷ lệ cần test các giá trị sát biên và quy tắc làm tròn rõ ràng.
- **Tác vụ chạy lại:** nếu quy trình có thể được thực hiện nhiều lần, kiểm tra idempotency để tránh ghi nhận hoặc thu phí trùng.

Với thay đổi schema hoặc migration, cần có kiểm thử migration và kiểm thử tích hợp trên dữ liệu đại diện. Unit test cho quy tắc nghiệp vụ không thể chứng minh migration thật chuyển dữ liệu đúng.

## 8. Tránh những sai lầm khi cập nhật regression suite

- **Chỉ sửa test đang đỏ:** điều này có thể làm yêu cầu mới chạy đúng nhưng bỏ qua những luồng khác dùng chung quy tắc.
- **Xóa test cũ vì không còn phù hợp bề ngoài:** trước khi xóa, xác định test đó bảo vệ hành vi nào. Có thể cần cập nhật dữ liệu hoặc chuyển test sang một quy tắc mới thay vì loại bỏ hoàn toàn.
- **Đổi expected để test xanh mà không có căn cứ:** mỗi thay đổi kỳ vọng phải được giải thích bằng yêu cầu nghiệp vụ hoặc lỗi đã xác nhận.
- **Mock quá sâu:** test xác minh chi tiết gọi nội bộ có thể hỏng sau refactor dù kết quả đúng. Ưu tiên hành vi quan sát được; xác minh tương tác khi nó là một phần hợp đồng.
- **Chỉ chạy unit test:** thay đổi ở adapter, truy vấn, cấu hình hoặc serialization có thể cần kiểm thử tích hợp.
- **Dùng dữ liệu phụ thuộc thời gian thực:** ngày hiện tại, tỷ giá hoặc cấu hình bên ngoài có thể làm test không ổn định. Cố định thời gian và dữ liệu đầu vào trong test.
- **Bộ test quá chậm:** phân loại test nhanh và test tích hợp, chạy nhóm phù hợp trong quá trình phát triển và chạy toàn bộ pipeline theo chính sách CI.

## 9. Checklist trước khi hoàn tất thay đổi

Trước khi kết thúc một thay đổi quy tắc nghiệp vụ, hãy kiểm tra:

1. Quy tắc mới và các ngoại lệ đã được diễn đạt rõ chưa?
2. Test mới có thất bại trước khi triển khai vì đúng hành vi còn thiếu không?
3. Các giá trị biên và lớp đầu vào quan trọng đã được bao phủ chưa?
4. Hành vi cũ ngoài phạm vi thay đổi có test hồi quy bảo vệ chưa?
5. Những luồng khác dùng chung quy tắc có được xem xét không?
6. Các tác dụng phụ như lưu dữ liệu, thanh toán và gửi thông báo có đúng điều kiện không?
7. Test tích hợp hoặc contract test có cần thiết cho adapter, cấu hình hay dữ liệu không?
8. Mọi thay đổi expected có lý do rõ ràng từ yêu cầu không?
9. Toàn bộ test liên quan có xanh sau refactor không?

Kiểm thử hồi quy giúp thay đổi quy tắc nghiệp vụ có kiểm soát: test mới chứng minh hành vi được bổ sung, test cũ bảo vệ hành vi vẫn đúng và test ở ranh giới xác nhận các thành phần tiếp tục phối hợp chính xác. Khi kết hợp với Red–Green–Refactor, bộ kiểm thử trở thành lưới an toàn để phần mềm tiến hóa mà không vô tình làm mất những cam kết nghiệp vụ đã có.
