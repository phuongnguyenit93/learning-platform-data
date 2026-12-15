# Phân biệt danh sách ý tưởng với việc viết sẵn toàn bộ ca kiểm thử

Khi chuẩn bị kiểm thử cho một tính năng, nhóm thường cần ghi lại những điều muốn kiểm tra: dữ liệu hợp lệ, giá trị biên, lỗi phụ thuộc, trạng thái đặc biệt và các tình huống người dùng có thể gặp. Danh sách này hữu ích để định hướng suy nghĩ và tránh bỏ quên rủi ro. Tuy nhiên, danh sách ý tưởng kiểm thử không đồng nghĩa với việc phải viết sẵn toàn bộ ca kiểm thử chi tiết trước khi bắt đầu phát triển.

Trong Test-Driven Development (TDD), nhóm chọn một hành vi nhỏ, mô tả nó bằng một kiểm thử có thể chạy, xác nhận kiểm thử thất bại, rồi viết mã vừa đủ để kiểm thử đạt. Sau đó nhóm refactor và tiếp tục với ví dụ tiếp theo. Vì hiểu biết về yêu cầu và thiết kế tăng dần trong quá trình làm việc, danh sách ý tưởng nên là một bản đồ linh hoạt để chọn bước kế tiếp. Các ca kiểm thử thực thi được được bổ sung theo từng vòng, dựa trên quy tắc đã xác nhận và phản hồi từ mã đang chạy.

Bài học này thuộc phần **Danh sách kiểm thử** của mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`. Mục tiêu là biết cách ghi lại phạm vi cần khám phá, ưu tiên ý tưởng, chuyển từng ý tưởng thành ví dụ cụ thể và kiểm thử tự động, đồng thời tránh biến một danh sách dự kiến thành một bộ ca kiểm thử đồ sộ, cứng nhắc và nhanh lỗi thời.

## Danh sách ý tưởng kiểm thử là gì?

Danh sách ý tưởng kiểm thử (test idea list) là tập hợp ngắn gọn những hành vi, điều kiện, câu hỏi hoặc rủi ro mà nhóm muốn xem xét trong quá trình phát triển. Mỗi mục nhắc người viết kiểm thử về một hướng cần khám phá, nhưng chưa nhất thiết phải chứa đầy đủ tiền điều kiện, dữ liệu, từng bước thao tác và kết quả mong đợi.

Ví dụ, với chức năng tính phí vận chuyển, danh sách ý tưởng có thể gồm:

- Đơn hàng thấp hơn ngưỡng miễn phí.
- Đơn hàng đúng bằng ngưỡng.
- Đơn hàng cao hơn ngưỡng.
- Đơn hàng có mã giảm giá.
- Giỏ hàng có sản phẩm không đủ điều kiện.
- Địa chỉ giao hàng thuộc khu vực chưa hỗ trợ.
- Dịch vụ tra cứu phí vận chuyển không phản hồi.
- Người dùng thay đổi giỏ hàng sau khi xem phí.

Các mục này giúp nhóm nhìn thấy phạm vi hành vi cần thảo luận. Chúng chưa khẳng định chính sách nào đúng. Chẳng hạn, ý tưởng “đơn hàng có mã giảm giá” đặt ra câu hỏi: ngưỡng miễn phí dựa trên tổng tiền trước hay sau khi áp dụng mã? Nhóm cần xác nhận quy tắc nghiệp vụ trước khi ghi kết quả mong đợi vào một kiểm thử.

Danh sách ý tưởng có thể được ghi trong bảng công việc, ghi chú của buổi phân tích, thẻ trên bảng nhóm hoặc một checklist trong tài liệu tính năng. Nó có thể thay đổi khi nhóm phát hiện rủi ro mới, làm rõ yêu cầu hoặc loại bỏ giả định không còn phù hợp.

## Ca kiểm thử chi tiết và kiểm thử tự động khác nhau thế nào?

Ca kiểm thử (test case) mô tả một tình huống cụ thể cần xác minh. Tùy mục đích, ca kiểm thử có thể ghi bối cảnh, tiền điều kiện, dữ liệu đầu vào, hành động và kết quả mong đợi. Khi được mã hóa bằng JUnit, ca kiểm thử trở thành một kiểm thử tự động có thể chạy lặp lại.

Ví dụ, một mục ý tưởng “kiểm tra đúng ngưỡng miễn phí vận chuyển” có thể được chuyển thành ca kiểm thử cụ thể sau khi chính sách đã được xác nhận:

| Thành phần | Nội dung |
|---|---|
| Bối cảnh | Chính sách miễn phí khi tổng tiền hàng đủ điều kiện từ 500.000 đồng trở lên |
| Đầu vào | Tổng tiền hàng đủ điều kiện là 500.000 đồng |
| Hành động | Gọi hàm tính phí vận chuyển |
| Kết quả mong đợi | Phí vận chuyển bằng 0 đồng |

Mục ý tưởng có thể dẫn đến nhiều ca kiểm thử khác nhau. Ngược lại, một ca kiểm thử có thể bao phủ một ví dụ đại diện cho một nhánh của quy tắc. Không nên coi số lượng mục trong danh sách ý tưởng là số lượng ca kiểm thử cần viết.

| Khía cạnh | Danh sách ý tưởng kiểm thử | Ca kiểm thử chi tiết / kiểm thử tự động |
|---|---|---|
| Mục đích | Gợi ý điều cần khám phá và rủi ro cần xem xét | Xác minh một hành vi cụ thể |
| Mức chi tiết | Ngắn gọn, có thể là câu hỏi | Có dữ liệu, hành động và kết quả rõ ràng |
| Thời điểm | Có thể hình thành từ lúc phân tích yêu cầu | Được bổ sung khi quy tắc đủ rõ để kiểm chứng |
| Tính ổn định | Thường thay đổi khi hiểu biết tăng lên | Cần ổn định, lặp lại được và bảo vệ hành vi đã thống nhất |
| Cách sử dụng | Chọn việc cần làm tiếp theo | Chạy tự động để xác nhận hành vi và phát hiện hồi quy |

Danh sách ý tưởng trả lời câu hỏi “còn điều gì cần nghĩ tới?”. Ca kiểm thử trả lời câu hỏi “với tình huống cụ thể này, hệ thống phải làm gì?”. Hai loại tài liệu hỗ trợ nhau nhưng có vai trò khác nhau.

## Vì sao không nên viết sẵn toàn bộ ca kiểm thử?

Viết trước một số ý tưởng giúp nhóm chuẩn bị tốt. Viết sẵn tất cả ca kiểm thử chi tiết trước khi hiểu rõ tính năng lại có thể tạo ra nhiều chi phí và giả định không cần thiết.

**Yêu cầu có thể chưa đủ rõ.** Khi chưa biết cách xử lý một ngưỡng, một ngoại lệ hoặc một trạng thái, người viết có thể tự đặt kết quả mong đợi. Nếu các kiểm thử đó được tạo hàng loạt, nhóm phải sửa nhiều ca khi quyết định nghiệp vụ thay đổi.

**Thiết kế phần mềm còn đang hình thành.** TDD dùng kiểm thử để khám phá API và trách nhiệm của thành phần. Viết sẵn toàn bộ kịch bản chi tiết có thể buộc nhóm bám vào một cách sử dụng hoặc cấu trúc chưa được kiểm chứng.

**Nhiều ca kiểm thử có thể trùng lặp.** Một số ý tưởng ban đầu có thể được bao phủ bởi cùng một quy tắc hoặc một kiểm thử tham số hóa. Viết mọi trường hợp thành các phương thức riêng trước khi thử nghiệm dễ tạo ra mã kiểm thử dài, khó bảo trì.

**Danh sách dễ lỗi thời.** Trong phát triển linh hoạt, yêu cầu và hiểu biết về sản phẩm thay đổi. Một bộ ca kiểm thử chi tiết được chuẩn bị quá sớm có thể không còn phản ánh chính sách hiện tại.

**Phản hồi đến muộn.** TDD khuyến khích viết và chạy kiểm thử theo vòng nhỏ. Nếu dành nhiều thời gian viết toàn bộ kịch bản trước khi chạy lần đầu, nhóm trì hoãn phản hồi từ mã thật và có thể đầu tư vào những tình huống chưa cần thiết.

Điều này không có nghĩa là bỏ qua phân tích hoặc chỉ nghĩ đến một kiểm thử tại một thời điểm. Nhóm vẫn nên lập bản đồ rủi ro và xác định các nhóm hành vi quan trọng. Điểm khác biệt là chỉ chuyển những ví dụ đã đủ rõ và có giá trị thành ca kiểm thử thực thi được theo nhu cầu của từng vòng phát triển.

## Cách xây dựng danh sách ý tưởng có ích

Danh sách tốt cần đủ rộng để nhắc đến rủi ro quan trọng, nhưng đủ gọn để nhóm có thể sử dụng. Có thể bắt đầu bằng cách phân nhóm hành vi thay vì cố viết từng bước chi tiết.

### Nhóm theo quy tắc nghiệp vụ

Ghi lại những quyết định mà tính năng phải đưa ra. Với chức năng phí vận chuyển, các quy tắc có thể gồm điều kiện miễn phí, cách tính tổng tiền đủ điều kiện, khu vực giao hàng và cách xử lý sản phẩm bị loại trừ.

### Nhóm theo dữ liệu đầu vào

Xem xét đầu vào thông thường, giá trị biên, dữ liệu rỗng, dữ liệu sai định dạng, giá trị âm và giới hạn lớn nhất hoặc nhỏ nhất. Với quy tắc có ngưỡng, ghi ý tưởng cho giá trị ngay dưới, đúng tại và ngay trên ngưỡng.

### Nhóm theo trạng thái và luồng

Xem xét trạng thái trước và sau hành động, thao tác lặp lại, hủy thao tác, gửi lại yêu cầu, chuyển trạng thái không hợp lệ và các bước có thể xảy ra theo thứ tự khác nhau.

### Nhóm theo phụ thuộc và lỗi môi trường

Ghi các rủi ro liên quan đến cơ sở dữ liệu, dịch vụ HTTP, hệ thống tệp, thời gian, tính ngẫu nhiên, hết thời gian chờ và phản hồi lỗi. Xác định ý tưởng nào có thể kiểm thử đơn vị bằng test double và ý tưởng nào cần kiểm thử tích hợp.

### Nhóm theo chất lượng và rủi ro

Tùy tính năng, xem xét quyền truy cập, dữ liệu nhạy cảm, hiệu năng, khả năng chịu tải, tính nhất quán và khả năng sử dụng. TDD ở mức đơn vị không thay thế các hoạt động kiểm thử chuyên biệt này, nhưng danh sách ý tưởng giúp nhóm nhận ra rủi ro cần một hình thức xác minh khác.

Ví dụ danh sách ban đầu cho chức năng phí vận chuyển:

| Nhóm | Ý tưởng | Câu hỏi hoặc rủi ro cần làm rõ |
|---|---|---|
| Quy tắc | Ngưỡng miễn phí | Ngưỡng có bao gồm giá trị bằng ngưỡng không? |
| Quy tắc | Mã giảm giá | Tổng tiền được xét trước hay sau giảm giá? |
| Dữ liệu | Giỏ hàng rỗng | Trả về phí, từ chối hay yêu cầu thêm sản phẩm? |
| Biên | Giá trị quanh ngưỡng | Có nhầm lẫn giữa `>` và `>=` không? |
| Trạng thái | Thay đổi giỏ hàng | Phí được tính lại khi số lượng thay đổi không? |
| Phụ thuộc | Dịch vụ vận chuyển lỗi | Hiển thị lỗi hay dùng chính sách dự phòng? |
| Khu vực | Địa chỉ ngoài vùng hỗ trợ | Có thông báo và ngăn tạo đơn không? |

Danh sách này là bản đồ khám phá. Các câu hỏi chưa được trả lời nên được giữ rõ ràng để trao đổi với người có thẩm quyền nghiệp vụ.

## Ưu tiên ý tưởng thay vì triển khai tất cả cùng lúc

Không phải mọi ý tưởng đều có cùng mức quan trọng hoặc cần được thực hiện ngay. Hãy ưu tiên dựa trên tác động nếu lỗi xảy ra, khả năng xảy ra lỗi, mức độ chưa rõ của yêu cầu và chi phí kiểm chứng.

Một cách đơn giản là phân loại:

- **Cần xác minh trước:** quy tắc cốt lõi, dữ liệu có ảnh hưởng đến tiền hoặc quyền lợi, ngưỡng quan trọng và điều kiện có thể chặn luồng chính.
- **Cần xem xét trong tính năng:** các nhánh phổ biến, trạng thái thay đổi và lỗi phụ thuộc có khả năng xảy ra.
- **Có thể bổ sung sau:** tình huống ít gặp, tối ưu phụ hoặc rủi ro thấp đã có biện pháp kiểm soát khác.

Thứ tự này không phải cam kết bỏ qua các rủi ro thấp. Nó giúp nhóm chọn một ví dụ tiếp theo có giá trị cao và tránh tạo hàng loạt kiểm thử trước khi biết điều gì cần thiết.

Ví dụ, với tính năng tính phí vận chuyển, nhóm có thể ưu tiên xác minh ngưỡng miễn phí trước vì nó quyết định giá hiển thị cho khách hàng. Sau đó, nhóm xử lý cách tính tổng tiền khi có mã giảm giá, rồi đến khu vực không hỗ trợ và lỗi dịch vụ ngoài. Nếu trong quá trình phát triển phát hiện thao tác thay đổi giỏ hàng làm phí bị cũ, ý tưởng mới được đưa lên đầu danh sách.

## Chuyển từng ý tưởng thành kiểm thử trong TDD

Hãy thực hiện theo một vòng lặp ngắn:

1. **Chọn một ý tưởng:** chọn mục có giá trị cao và đủ rõ để biến thành một ví dụ.
2. **Làm rõ kết quả:** nếu chưa biết kết quả mong đợi, trao đổi để thống nhất quy tắc trước khi viết assertion.
3. **Viết một kiểm thử:** đặt tên theo hành vi, chuẩn bị đầu vào và xác nhận kết quả quan sát được.
4. **Chạy kiểm thử:** xác nhận nó thất bại vì hành vi chưa được triển khai, không phải do lỗi cấu hình hoặc môi trường.
5. **Viết mã tối thiểu:** thay đổi mã để kiểm thử chuyển xanh.
6. **Refactor:** cải thiện thiết kế khi kiểm thử đang xanh và chạy lại bộ kiểm thử liên quan.
7. **Cập nhật danh sách:** đánh dấu ý tưởng đã được xử lý, thêm câu hỏi hoặc rủi ro mới vừa phát hiện và chọn vòng tiếp theo.

Ví dụ, giả sử nhóm đã xác nhận quy tắc “đơn hàng có tổng tiền hàng đủ điều kiện từ 500.000 đồng trở lên được miễn phí vận chuyển”. Bắt đầu với ý tưởng kiểm tra đúng ngưỡng:

```java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeePolicyTest {
    @Test
    void waivesShippingAtTheMinimumEligibleSubtotal() {
        ShippingFeePolicy policy = new ShippingFeePolicy();

        assertEquals(0L, policy.feeFor(500_000L));
    }
}
```

Lúc đầu, phương thức có thể chưa được triển khai hoặc trả về phí tiêu chuẩn. Kiểm thử phải chạy và thất bại đúng vì kết quả chưa đáp ứng quy tắc. Sau đó triển khai vừa đủ để kiểm thử đạt. Tiếp theo, chọn ý tưởng “ngay dưới ngưỡng phải trả phí” và bổ sung một kiểm thử riêng:

```java
@Test
void chargesShippingBelowTheMinimumEligibleSubtotal() {
    ShippingFeePolicy policy = new ShippingFeePolicy();

    assertEquals(30_000L, policy.feeFor(499_999L));
}
```

Khi đã có nhiều ví dụ cùng quy tắc, có thể refactor chúng thành kiểm thử tham số hóa. Chẳng hạn:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeePolicyTest {
    private final ShippingFeePolicy policy = new ShippingFeePolicy();

    @ParameterizedTest
    @CsvSource({
        "499999, 30000",
        "500000, 0",
        "500001, 0"
    })
    void calculatesFeeAroundTheFreeShippingThreshold(
        long subtotal,
        long expectedFee
    ) {
        assertEquals(expectedFee, policy.feeFor(subtotal));
    }
}
```

Kiểm thử tham số hóa là cách biểu diễn nhiều ví dụ đã chọn cho cùng một quy tắc. Nó không thay thế việc lập danh sách ý tưởng: danh sách vẫn giúp nhóm nhận ra các quy tắc khác như mã giảm giá, sản phẩm bị loại trừ hoặc lỗi dịch vụ. Các ý tưởng đó sẽ được chuyển thành kiểm thử khi được ưu tiên và làm rõ.

## Duy trì danh sách trong suốt quá trình phát triển

Danh sách ý tưởng nên được xem lại mỗi khi có thông tin mới. Sau một vòng Red–Green–Refactor, có thể xảy ra một số việc:

- Một ý tưởng đã được xác minh và có kiểm thử tự động bảo vệ hành vi.
- Một ý tưởng được tách thành nhiều quy tắc nhỏ hơn.
- Một câu hỏi được trả lời và không còn là rủi ro.
- Một kiểm thử làm lộ ra trường hợp mới mà nhóm chưa nghĩ tới.
- Một ý tưởng không còn phù hợp vì phạm vi tính năng đã thay đổi.
- Một mục cần chuyển sang kiểm thử tích hợp, kiểm thử chấp nhận hoặc kiểm thử hiệu năng thay vì kiểm thử đơn vị.

Có thể quản lý trạng thái bằng các nhãn đơn giản như `Chưa xem xét`, `Cần làm rõ`, `Đã chọn`, `Đã có kiểm thử`, `Chuyển loại kiểm thử` và `Không còn áp dụng`. Không cần xây dựng một quy trình quản lý nặng nề cho một danh sách nhỏ; mục tiêu là giúp nhóm biết việc nào còn mở và vì sao.

Khi một kiểm thử phát hiện lỗi hồi quy, hãy xem xét bổ sung ý tưởng tương ứng vào danh sách hoặc ghi nhận trực tiếp trong bộ kiểm thử nếu quy tắc đã rõ. Bản thân kiểm thử tự động là tài sản lâu dài; danh sách ý tưởng là công cụ định hướng, có thể được điều chỉnh để tránh trùng lặp với các kiểm thử đã có.

## Khi nào cần viết ca kiểm thử chi tiết trước?

Không phải mọi hoạt động kiểm thử đều áp dụng TDD theo cùng một cách. Một số bối cảnh cần kế hoạch và ca kiểm thử chi tiết trước khi thực thi, chẳng hạn kiểm thử chấp nhận với khách hàng, kiểm thử tuân thủ, kiểm thử thủ công theo quy trình vận hành, kiểm thử hồi quy cho hệ thống lớn hoặc kiểm thử cần phối hợp nhiều nhóm và môi trường.

Trong những trường hợp đó, ca kiểm thử chi tiết giúp xác định trách nhiệm, dữ liệu, điều kiện thực hiện và bằng chứng cần lưu. Nhóm vẫn có thể bắt đầu bằng danh sách ý tưởng để xác định phạm vi, sau đó chuyển các mục đã thống nhất thành kịch bản chính thức. Đây là nhu cầu của hoạt động kiểm thử cụ thể, không phải lý do để mọi kiểm thử đơn vị trong TDD đều phải được viết thành kịch bản hoàn chỉnh từ đầu.

Với kiểm thử đơn vị trong TDD, ưu tiên kiểm thử nhỏ, độc lập, nhanh và tập trung vào hành vi. Với hoạt động cần truy vết, phê duyệt hoặc bằng chứng theo quy trình, sử dụng mức tài liệu hóa phù hợp. Điều quan trọng là chọn cách làm theo rủi ro và mục đích kiểm thử.

## Những sai lầm thường gặp

- **Biến danh sách ý tưởng thành hợp đồng cố định:** các mục chưa được làm rõ bị hiểu nhầm là yêu cầu đã thống nhất. Hãy ghi câu hỏi mở và người cần xác nhận.
- **Viết trước mọi ca kiểm thử:** nhóm đầu tư vào dữ liệu và kết quả giả định, sau đó phải sửa hàng loạt khi hiểu biết thay đổi. Hãy chuyển từng ý tưởng thành kiểm thử theo vòng phát triển.
- **Chỉ giữ một ý tưởng chung chung:** mục “kiểm tra phí vận chuyển” không nhắc được ngưỡng, mã giảm giá hay khu vực. Hãy chia thành các hướng khám phá có ý nghĩa.
- **Coi mục ý tưởng là kiểm thử đã chạy:** một dòng checklist không chứng minh phần mềm hoạt động. Chỉ đánh dấu đã có kiểm thử khi có kiểm thử thực thi được và kết quả chạy phù hợp.
- **Tạo quá nhiều kiểm thử trùng lặp:** nhiều phương thức giống nhau có thể được thay bằng một kiểm thử tham số hóa khi chúng cùng xác minh một quy tắc.
- **Không cập nhật danh sách:** mục đã được xử lý vẫn nằm ở trạng thái chưa rõ, trong khi rủi ro mới không được ghi nhận. Hãy xem lại danh sách sau các vòng quan trọng.
- **Chỉ tập trung vào kiểm thử đơn vị:** danh sách bỏ qua rủi ro tích hợp, giao diện, hiệu năng hoặc bảo mật. Hãy chuyển các mục phù hợp sang loại kiểm thử có khả năng xác minh chúng.
- **Dùng số lượng ca kiểm thử làm thước đo chất lượng:** nhiều ca không bảo đảm bao phủ đúng rủi ro. Hãy đánh giá tính rõ ràng của quy tắc, chất lượng ví dụ và khả năng phát hiện lỗi.

## Danh sách kiểm tra khi rà soát test idea list

Trước khi chọn ý tưởng tiếp theo, nhóm có thể tự hỏi:

- [ ] Danh sách có đề cập các quy tắc nghiệp vụ quan trọng không?
- [ ] Các giá trị biên, dữ liệu không hợp lệ và trạng thái đặc biệt đã được cân nhắc chưa?
- [ ] Những câu hỏi chưa có câu trả lời được ghi rõ là chưa thống nhất chưa?
- [ ] Các phụ thuộc bên ngoài và lỗi môi trường có được xem xét không?
- [ ] Ý tưởng nào có rủi ro cao nhất và nên được xác minh trước?
- [ ] Mục nào đã có kiểm thử tự động, mục nào cần loại kiểm thử khác?
- [ ] Danh sách có mục trùng lặp hoặc không còn phù hợp cần cập nhật không?

## Kết luận

Danh sách ý tưởng kiểm thử giúp nhóm nhìn thấy các hành vi và rủi ro cần khám phá; ca kiểm thử chi tiết và kiểm thử tự động xác minh một tình huống cụ thể với kết quả mong đợi rõ ràng. Trong TDD, nên lập bản đồ ý tưởng đủ rộng, làm rõ quy tắc, rồi chuyển từng ví dụ có giá trị thành kiểm thử qua các vòng Red–Green–Refactor. Cách làm này giữ được sự chuẩn bị cần thiết, tạo phản hồi sớm và cho phép danh sách thay đổi cùng hiểu biết của nhóm mà không phải duy trì trước một bộ kịch bản chưa được kiểm chứng.
