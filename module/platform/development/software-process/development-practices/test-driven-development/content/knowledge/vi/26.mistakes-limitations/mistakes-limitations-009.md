# Giới hạn của TDD với trải nghiệm người dùng, thuộc tính hệ thống và yêu cầu chưa rõ

Test-Driven Development (TDD) rất hữu ích khi nhóm có thể mô tả một hành vi mong đợi bằng đầu vào, hành động và kết quả có thể quan sát. Tuy nhiên, không phải mọi câu hỏi sản phẩm đều có đáp án đủ rõ để viết test trước. Một yêu cầu như “màn hình thanh toán phải dễ dùng”, “dịch vụ phải nhanh” hoặc “hệ thống cần an toàn” chưa xác định được một kết quả cụ thể để assertion. Những vấn đề này cần khám phá người dùng, thử nghiệm thiết kế, đo lường trong môi trường đại diện, phân tích rủi ro và kiểm thử chuyên biệt.

Giới hạn đó không làm TDD mất giá trị. Nó cho biết TDD nên được dùng ở đâu trong một vòng phát triển rộng hơn. Nhóm có thể dùng nghiên cứu và prototype để tìm hiểu trải nghiệm, thảo luận ví dụ để làm rõ yêu cầu, rồi áp dụng TDD cho các quy tắc và hành vi đã đủ rõ. Với hiệu năng, bảo mật, khả năng phục hồi và khả năng truy cập, test tự động vẫn có vai trò nhưng cần kết hợp với phép đo, đánh giá chuyên môn và thử nghiệm ở cấp hệ thống.

Trong mô-đun SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT, TDD giúp mô tả hành vi bằng test thất bại, viết mã vừa đủ rồi refactor. Bài học này tập trung vào việc nhận ra khi nào hành vi chưa thể được đặc tả chính xác, cách bổ sung phương pháp khám phá và cách đưa kết quả học được trở lại vòng Red–Green–Refactor. Mục tiêu là chọn đúng công cụ cho câu hỏi cần trả lời, thay vì ép mọi vấn đề thành một unit test.

## TDD cần một hành vi đủ rõ để kiểm tra

Một test có ý nghĩa cần ít nhất ba yếu tố:

- **Điều kiện đầu vào:** dữ liệu, trạng thái hoặc bối cảnh mà hệ thống đang có.
- **Hành động:** điều người dùng hoặc thành phần khác thực hiện.
- **Kết quả mong đợi:** thay đổi hoặc phản hồi có thể quan sát và đối chiếu.

Ví dụ, “khi khách hàng nhập mã giảm giá hợp lệ, tổng tiền được giảm 10%” có thể được làm rõ bằng một đầu vào, quy tắc và kết quả tính toán. Ngược lại, “trang thanh toán phải đẹp và dễ hiểu” chưa cho biết ai là người dùng, nhiệm vụ nào cần hoàn thành, điều gì gây khó khăn hoặc thế nào được xem là dễ hiểu.

TDD không tự tìm ra yêu cầu còn thiếu. Nếu nhóm viết test dựa trên giả định chưa được xác minh, test có thể khóa một hành vi sai vào codebase. Khi test xanh, điều đó chỉ chứng minh mã khớp với kỳ vọng đã viết; nó không chứng minh kỳ vọng đó đúng với nhu cầu người dùng.

Trước khi viết test, hãy tự hỏi:

1. Ai đang cần hành vi này và họ đang cố hoàn thành nhiệm vụ nào?
2. Điều kiện nào làm hành vi thay đổi?
3. Kết quả nào có thể quan sát hoặc đo lường?
4. Có quyết định nghiệp vụ nào còn chưa được thống nhất?
5. Cần khám phá thêm bằng dữ liệu, prototype, nghiên cứu hay thử nghiệm hệ thống không?

Nếu chưa trả lời được, bước tiếp theo có thể là làm rõ yêu cầu hoặc thử nghiệm giả thuyết, chưa nhất thiết là viết code.

## Giới hạn với trải nghiệm người dùng

Trải nghiệm người dùng (User Experience - UX) bao gồm cách người dùng hiểu, tìm thấy, học và hoàn thành nhiệm vụ trong một sản phẩm. UX chịu ảnh hưởng của nhiều yếu tố: ngôn ngữ, thứ tự thông tin, khả năng nhận biết, kỳ vọng, bối cảnh sử dụng, thiết bị, khả năng tiếp cận và cảm xúc. Một assertion đơn lẻ thường không thể đại diện cho toàn bộ trải nghiệm đó.

Ví dụ, test có thể xác nhận nút “Thanh toán” hiển thị và khi nhấn thì tạo yêu cầu thanh toán. Nhưng test đó không cho biết:

- Người dùng có nhận ra nút là bước tiếp theo hay không.
- Nhãn nút có dễ hiểu với nhóm người dùng mục tiêu không.
- Thông tin phí và tổng tiền có được nhìn thấy trước khi xác nhận không.
- Người dùng có thể sửa địa chỉ mà không mất dữ liệu đã nhập không.
- Luồng có gây nhầm lẫn hoặc tạo cảm giác không an toàn không.
- Người dùng dùng trình đọc màn hình hoặc chỉ bàn phím có hoàn thành được nhiệm vụ không.

Các câu hỏi này cần nghiên cứu người dùng, đánh giá khả năng sử dụng, kiểm tra khả năng truy cập và thử nghiệm trên giao diện thực tế.

### Điều TDD có thể bảo vệ trong giao diện

Khi yêu cầu tương tác đã rõ, TDD vẫn có thể bảo vệ những hành vi giao diện có thể mô tả:

- Nút xác nhận bị vô hiệu hóa khi biểu mẫu chưa hợp lệ.
- Thông báo lỗi gắn với trường nhập tương ứng.
- Khi gửi biểu mẫu thành công, người dùng được điều hướng tới trang xác nhận.
- Khi tải dữ liệu, trạng thái đang tải được thể hiện và không cho gửi lặp.
- Nhãn và trạng thái có thể được đọc bởi công nghệ hỗ trợ.
- Khi người dùng quay lại bước trước, dữ liệu đã nhập vẫn được giữ theo yêu cầu.

Những hành vi này nên được kiểm tra ở lớp phù hợp: unit test cho logic hoặc view model, component test cho trạng thái giao diện và end-to-end test cho luồng quan trọng qua trình duyệt.

### Điều TDD không thể tự xác nhận về UX

TDD không thể tự xác định rằng:

- Bố cục có trực quan với người dùng mục tiêu hay không.
- Nội dung hướng dẫn có dễ hiểu trong bối cảnh thật không.
- Một luồng có quá nhiều bước hoặc gây mệt mỏi không.
- Màu sắc, khoảng cách, thứ bậc thị giác có truyền đạt đúng ý nghĩa không.
- Người dùng có tin tưởng cách sản phẩm giải thích quyền riêng tư hoặc thanh toán không.
- Một thiết kế mới thực sự cải thiện tỷ lệ hoàn thành nhiệm vụ hay không.

Các nhận định đó cần được kiểm tra bằng quan sát và dữ liệu người dùng. Test tự động có thể bảo vệ những quyết định đã được xác nhận, nhưng không thay thế quá trình khám phá và đánh giá trải nghiệm.

## Kết hợp TDD với nghiên cứu và kiểm thử khả năng sử dụng

Khi yêu cầu UX còn mở, hãy dùng các phương pháp khám phá trước hoặc song song với phát triển:

| Phương pháp | Câu hỏi có thể trả lời | Kết quả có thể đưa vào phát triển |
|---|---|---|
| Phỏng vấn người dùng | Người dùng đang gặp vấn đề gì và vì sao? | Nhu cầu, mục tiêu, giả định cần xác minh |
| Quan sát nhiệm vụ | Người dùng thực hiện công việc hiện tại như thế nào? | Điểm vướng, thao tác thừa, ngôn ngữ thực tế |
| Prototype giấy hoặc tương tác | Người dùng có hiểu cấu trúc và luồng dự kiến không? | Phản hồi sớm trước khi xây dựng đầy đủ |
| Usability testing | Người dùng có hoàn thành nhiệm vụ và gặp khó ở đâu? | Bằng chứng về khả năng tìm thấy, hiểu và hoàn thành |
| Accessibility review | Người dùng với các khả năng khác nhau có sử dụng được không? | Vấn đề về bàn phím, focus, nhãn, tương phản và ngữ nghĩa |
| Phân tích dữ liệu sử dụng | Người dùng bỏ cuộc ở bước nào và xu hướng thay đổi ra sao? | Giả thuyết để nghiên cứu sâu hơn |
| A/B test | Biến thể nào tạo kết quả tốt hơn trong một chỉ số đã chọn? | Bằng chứng định lượng trong điều kiện thử nghiệm |

Không phải dự án nào cũng cần mọi phương pháp. Chọn cách phù hợp với rủi ro, quy mô người dùng, thời gian và câu hỏi đang cần trả lời. Phỏng vấn giúp hiểu lý do và ngữ cảnh; dữ liệu hành vi cho biết điều gì đang xảy ra; usability testing quan sát trực tiếp cách người dùng tương tác. Một chỉ số chuyển đổi tăng không tự chứng minh trải nghiệm tổng thể tốt hơn nếu có tác động phụ như tăng nhầm lẫn hoặc giảm khả năng tiếp cận.

Sau khi nhóm hiểu hành vi cần hỗ trợ, hãy chuyển phát hiện thành các ví dụ cụ thể. Ví dụ: “Khi địa chỉ giao hàng không hợp lệ, người dùng nhìn thấy thông báo gần trường địa chỉ và dữ liệu các trường khác vẫn được giữ.” Hành vi này có thể được kiểm thử tự động. Câu hỏi “thông báo có đủ dễ hiểu không?” vẫn cần kiểm tra với người dùng.

## Ví dụ: từ yêu cầu UX mơ hồ đến hành vi có thể kiểm thử

Yêu cầu ban đầu:

> Trang thanh toán phải đơn giản, dễ dùng và không làm người dùng bối rối.

Yêu cầu này là mục tiêu thiết kế, chưa phải đặc tả kiểm thử. Nhóm cần tìm hiểu người dùng nào đang thanh toán, họ cần thông tin gì trước khi xác nhận và điểm nào thường khiến họ dừng lại.

Sau nghiên cứu và prototype, nhóm có thể rút ra một số hành vi:

| Phát hiện hoặc quyết định | Hành vi có thể đặc tả | Phương pháp xác minh |
|---|---|---|
| Người dùng cần thấy tổng tiền trước khi xác nhận | Tổng tiền và phí giao hàng xuất hiện trước thao tác xác nhận | Component test và usability test |
| Người dùng thường nhập sai mã bưu chính | Lỗi được gắn với trường tương ứng và không xóa các trường khác | Unit/component test |
| Người dùng muốn sửa địa chỉ trước thanh toán | Quay lại bước địa chỉ giữ nguyên các dữ liệu khác | Integration hoặc end-to-end test |
| Người dùng không nhận ra nút tiếp tục | Nhãn và vị trí nút được điều chỉnh sau thử nghiệm | Prototype/usability test, sau đó regression test nếu cần |

TDD phù hợp với các hành vi ở cột giữa sau khi nhóm đã thống nhất chúng. Usability testing xác minh người dùng có thực sự hiểu và hoàn thành nhiệm vụ. Khi thiết kế được điều chỉnh, test tự động bảo vệ các tương tác và quy tắc đã được xác nhận.

### Ví dụ kiểm thử logic biểu mẫu

Giả sử nhóm đã thống nhất quy tắc: khi địa chỉ giao hàng thiếu mã bưu chính, biểu mẫu không được gửi và phải báo lỗi cho trường đó.

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ShippingAddressValidatorTest {
    private final ShippingAddressValidator validator =
        new ShippingAddressValidator();

    @Test
    void rejectsAddressWithoutPostalCode() {
        ShippingAddress address =
            new ShippingAddress("12 Nguyen Hue", "Ho Chi Minh City", "");

        ValidationResult result = validator.validate(address);

        assertFalse(result.isValid());
        assertTrue(result.hasErrorFor("postalCode"));
    }
}
~~~

Test bảo vệ quy tắc validation đã được xác định. Nó không chứng minh vị trí, màu sắc hoặc câu chữ của thông báo lỗi có dễ hiểu với người dùng hay không. Những khía cạnh đó cần kiểm tra ở giao diện và với người dùng thật.

## Kiểm thử giao diện có thể mong manh

Kiểm thử end-to-end qua trình duyệt rất hữu ích để xác minh một luồng quan trọng, nhưng có thể trở nên mong manh nếu test phụ thuộc vào chi tiết trình bày không ổn định:

- Selector dựa trên cấu trúc DOM hoặc class CSS nội bộ.
- Chờ một khoảng thời gian cố định thay vì chờ trạng thái có ý nghĩa.
- So sánh screenshot quá nhạy với font, hệ điều hành, kích thước cửa sổ hoặc rendering.
- Một test kiểm tra quá nhiều bước và phụ thuộc dữ liệu của môi trường.
- Thay đổi bố cục nhỏ làm hỏng nhiều test dù hành vi không đổi.

Ưu tiên selector theo vai trò, nhãn truy cập hoặc nội dung mà người dùng nhận biết. Chờ điều kiện cụ thể như nút được bật hoặc thông báo xuất hiện, thay vì dùng thời gian chờ cố định. Giữ số lượng end-to-end test vừa đủ cho các luồng rủi ro cao; kiểm tra logic ở lớp thấp hơn để phản hồi nhanh.

Visual regression test có thể phát hiện thay đổi hình ảnh ngoài dự kiến, nhưng không tự đánh giá bố cục có dễ dùng hay không. Một screenshot giống hệt thiết kế cũ vẫn có thể thể hiện một thiết kế khó hiểu. Ngược lại, một thay đổi hình ảnh có chủ ý có thể tạo diff lớn mà không phải lỗi.

## Giới hạn với thuộc tính hệ thống

Thuộc tính hệ thống (system qualities hoặc quality attributes) mô tả cách hệ thống hoạt động, thay vì chỉ mô tả chức năng cụ thể. Chúng thường bao gồm:

- Hiệu năng và độ trễ.
- Khả năng mở rộng và thông lượng.
- Độ tin cậy và tính sẵn sàng.
- Khả năng phục hồi khi lỗi.
- Bảo mật và quyền riêng tư.
- Khả năng truy cập.
- Khả năng tương thích và khả năng vận hành.
- Khả năng bảo trì và quan sát hệ thống.

TDD có thể bảo vệ một số phần của các thuộc tính này bằng test nhỏ, ví dụ giới hạn kích thước đầu vào hoặc bảo đảm dữ liệu nhạy cảm không được ghi vào log. Nhưng một unit test xanh không chứng minh hệ thống đạt SLA, chịu được tải cao hoặc chống lại mọi kiểu tấn công. Những thuộc tính này phụ thuộc môi trường, cấu hình, dữ liệu, tải, hạ tầng và tương tác giữa nhiều thành phần.

| Thuộc tính | TDD có thể hỗ trợ | Cần bổ sung |
|---|---|---|
| Hiệu năng | Test quy tắc thuật toán, giới hạn kích thước hoặc số truy vấn ở mức phù hợp | Benchmark, load test, profiling trên môi trường đại diện |
| Khả năng mở rộng | Test xử lý phân trang, batch và giới hạn tài nguyên | Kiểm thử tải, thử nghiệm quy mô, đánh giá kiến trúc |
| Độ tin cậy | Test xử lý lỗi, retry, idempotency và trạng thái lỗi | Kiểm thử tích hợp, theo dõi lỗi thực tế, reliability exercise |
| Khả năng phục hồi | Test hành vi khi timeout hoặc dependency lỗi | Fault injection, chaos experiment có kiểm soát, diễn tập khôi phục |
| Bảo mật | Test quyền truy cập, validation và quy tắc bảo vệ dữ liệu | Threat modeling, security review, SAST/DAST, penetration test |
| Khả năng truy cập | Test nhãn, vai trò, focus và keyboard interaction | Accessibility audit và thử nghiệm với công nghệ hỗ trợ |
| Tương thích | Test hợp đồng và định dạng được hỗ trợ | Ma trận trình duyệt, thiết bị, hệ điều hành và phiên bản |
| Vận hành | Test health check, log hoặc metric có cấu trúc | Kiểm tra dashboard, alert, runbook và diễn tập vận hành |

Điều quan trọng là xác định tiêu chí chấp nhận có thể đo được. “Nhanh” cần được chuyển thành ngưỡng độ trễ ở một phân vị, dưới tải và cấu hình cụ thể. “Sẵn sàng” cần có mục tiêu uptime và cách đo. “An toàn” cần xác định tài sản, mối đe dọa và ranh giới tin cậy.

## Hiệu năng: test chức năng không thay thế benchmark

Một test chức năng có thể xác nhận API trả về đúng kết quả, nhưng không nói được hệ thống xử lý bao nhiêu yêu cầu mỗi giây hoặc độ trễ ở phân vị 95/99. Hiệu năng phụ thuộc vào phần cứng, dữ liệu, cache, mạng, cấu hình runtime, số kết nối đồng thời và tải nền.

TDD có thể giúp giữ các ràng buộc có thể kiểm tra:

- Truy vấn phải phân trang và không tải toàn bộ bảng.
- Kết quả batch không vượt giới hạn kích thước.
- Một luồng xử lý không thực hiện truy vấn lặp ngoài dự kiến.
- Bộ nhớ đệm trả về dữ liệu nhất quán theo chính sách.
- Thuật toán có độ phức tạp phù hợp với kích thước đầu vào được hỗ trợ.

Nhưng để xác nhận mục tiêu hiệu năng, cần benchmark hoặc load test với dữ liệu và môi trường đại diện. Kết quả cần ghi lại tải, thời gian chạy, cấu hình, warm-up, số lần lặp và phân vị độ trễ. Một benchmark chạy trên laptop không tự đại diện cho production.

Không nên đặt một assertion thời gian quá chặt trong unit test thông thường, ví dụ yêu cầu một phương thức luôn hoàn tất dưới 5 ms. Test đó dễ thất bại vì tải CI, garbage collection hoặc phần cứng khác nhau. Nếu có giới hạn hiệu năng cần bảo vệ, hãy dùng benchmark chuyên biệt và ngưỡng được hiệu chỉnh theo môi trường kiểm soát.

## Bảo mật: test không thay thế mô hình đe dọa

Bảo mật không chỉ là một tập điều kiện đầu vào. Nó liên quan đến đối thủ, quyền hạn, luồng dữ liệu, ranh giới tin cậy và hậu quả của việc khai thác. TDD có thể kiểm tra các quy tắc bảo mật đã xác định:

- Người dùng không có quyền không thể đọc tài nguyên.
- Dữ liệu đầu vào được kiểm tra và mã hóa đúng ở ranh giới phù hợp.
- Token hết hạn không được chấp nhận.
- Dữ liệu nhạy cảm không xuất hiện trong log theo hợp đồng.
- Một tài khoản không thể truy cập dữ liệu của tài khoản khác.

Ví dụ, kiểm thử quyền truy cập có thể xác nhận người dùng không sở hữu đơn hàng nhận kết quả từ chối. Tuy nhiên, test đó không chứng minh hệ thống không có lỗ hổng ở endpoint khác, cấu hình sai, dependency dễ bị khai thác hoặc lỗi logic trong một luồng ít được kiểm tra.

Đánh giá bảo mật cần kết hợp threat modeling, review kiến trúc, phân tích dependency, kiểm thử bảo mật tĩnh/động và penetration test phù hợp. Các hoạt động này tìm những loại rủi ro khác nhau; không một loại test nào thay thế được toàn bộ.

## Độ tin cậy và khả năng phục hồi cần kiểm tra ở cấp hệ thống

Một service có thể xử lý lỗi trong unit test nhưng vẫn thất bại khi database, broker hoặc dịch vụ bên ngoài gặp sự cố đồng thời. Độ tin cậy phụ thuộc vào timeout, retry, circuit breaker, giới hạn hàng đợi, transaction, khả năng khôi phục và hành vi khi nhiều thành phần lỗi cùng lúc.

TDD có thể mô tả từng quy tắc nhỏ:

- Không retry lỗi vĩnh viễn.
- Không vượt quá số lần thử tối đa.
- Cùng một idempotency key không tạo tác dụng phụ trùng.
- Khi dependency không sẵn sàng, service trả lỗi có kiểm soát.
- Trạng thái không bị chuyển sang hoàn tất khi transaction thất bại.

Nhưng cần kiểm thử tích hợp và fault injection để xác minh cách các thành phần phối hợp. Ví dụ, chủ động ngắt kết nối database trong môi trường thử nghiệm, làm broker chậm hoặc trả về timeout để quan sát hệ thống. Những thử nghiệm này phải có phạm vi và biện pháp bảo vệ phù hợp để không ảnh hưởng dịch vụ thật.

Một hệ thống có nhiều test unit xanh vẫn có thể thất bại do cấu hình timeout không đồng nhất, cạn connection pool hoặc thông điệp bị xử lý lặp. TDD nên là một phần của chiến lược kiểm thử nhiều lớp.

## Yêu cầu chưa rõ: khám phá trước khi khẳng định test

Yêu cầu chưa rõ thường chứa từ ngữ định tính như “nhanh”, “thân thiện”, “linh hoạt”, “an toàn” hoặc “hỗ trợ tốt”. Các từ này có thể hữu ích để mô tả mục tiêu, nhưng chưa đủ để làm oracle cho test.

Khi gặp yêu cầu chưa rõ:

1. Xác định người liên quan và quyết định cần đưa ra.
2. Hỏi ví dụ thực tế về tình huống thành công và thất bại.
3. Làm rõ thuật ngữ và trường hợp biên.
4. Ghi lại giả định chưa được xác minh.
5. Dùng prototype, spike kỹ thuật, nghiên cứu hoặc đo lường để giảm bất định.
6. Chuyển hiểu biết mới thành ví dụ cụ thể và tiêu chí chấp nhận.
7. Viết test cho phần đã đủ rõ, giữ câu hỏi còn mở trong backlog hoặc decision log.

Đừng viết test dựa trên cách hiểu riêng rồi coi test đó là đặc tả cuối cùng. Nếu nhiều người hiểu yêu cầu khác nhau, hãy đưa các ví dụ cụ thể ra thảo luận trước khi triển khai.

### Dùng ví dụ để làm rõ yêu cầu

Một kỹ thuật hữu ích là Example Mapping hoặc thảo luận theo cấu trúc:

- **Quy tắc:** điều gì phải đúng?
- **Ví dụ:** một tình huống cụ thể minh họa quy tắc.
- **Câu hỏi:** phần nào còn chưa rõ?
- **Giả định:** điều gì đang được tạm chấp nhận nhưng cần xác minh?

Ví dụ với giới hạn retry:

| Loại | Nội dung |
|---|---|
| Quy tắc | Tác vụ chỉ được gọi tối đa ba lần, tính cả lần đầu |
| Ví dụ | Lần đầu và lần hai thất bại tạm thời, lần ba thành công thì kết quả là thành công |
| Ví dụ | Lần ba vẫn thất bại thì không lên lịch lần thứ tư |
| Câu hỏi | Timeout không rõ phía nhận đã xử lý thì có được gửi lại không? |
| Giả định | API đích hỗ trợ idempotency key cho cùng một yêu cầu |

Các ví dụ đã rõ có thể chuyển thành test. Câu hỏi về trạng thái timeout cần được giải quyết với người sở hữu nghiệp vụ hoặc tích hợp trước khi viết kỳ vọng cố định.

## Khi nào nên dùng spike hoặc prototype trước TDD?

Spike là một thử nghiệm kỹ thuật ngắn nhằm trả lời câu hỏi chưa rõ về khả năng thực hiện, rủi ro hoặc công nghệ. Prototype là mô hình đơn giản để khám phá luồng, tương tác hoặc ý tưởng thiết kế. Cả hai có thể tạo ra kiến thức cần thiết trước khi đặc tả hành vi.

Nên cân nhắc spike hoặc prototype khi:

- Chưa biết thư viện hoặc nền tảng có hỗ trợ yêu cầu không.
- Chưa rõ giới hạn hiệu năng hoặc khả năng mở rộng.
- Luồng UX cần được người dùng thử trước khi chốt.
- Có nhiều phương án kiến trúc và chưa hiểu trade-off.
- Hệ thống legacy có hành vi chưa được tài liệu hóa.
- Yêu cầu có nhiều giả định ảnh hưởng tới thiết kế.

Spike nên có câu hỏi, thời hạn và kết quả mong đợi. Nếu tạo mã thử nghiệm, ghi rõ phần nào chỉ dùng để học và phần nào có thể tái sử dụng. Không nên âm thầm đưa prototype chưa được kiểm tra vào production.

Sau spike, nhóm có thể loại bỏ mã thử nghiệm, ghi lại quyết định và bắt đầu TDD cho phần hành vi đã rõ. Nếu spike cho thấy giả định ban đầu sai, đó vẫn là kết quả có giá trị vì nhóm tránh xây dựng sai hướng.

## TDD với yêu cầu phi chức năng

Yêu cầu phi chức năng cần được chuyển thành tiêu chí có thể kiểm tra ở cấp phù hợp. Ví dụ:

| Yêu cầu ban đầu | Cách làm rõ | Bằng chứng phù hợp |
|---|---|---|
| API phải nhanh | P95 dưới 300 ms ở 200 request/giây trong cấu hình đã nêu | Load test và benchmark |
| Dịch vụ phải sẵn sàng | Mục tiêu availability theo tháng và quy tắc đo | Monitoring, SLO report, resilience exercise |
| Dữ liệu phải an toàn | Xác định loại dữ liệu, quyền, threat và chính sách lưu trữ | Security test, review, audit |
| Giao diện phải truy cập được | Tiêu chí keyboard, focus, label, contrast và screen reader | Automated accessibility check kết hợp audit thủ công |
| Hệ thống chịu được lỗi broker | Xác định hành vi khi broker ngừng, phục hồi và giao lại message | Fault injection và integration test |

Sau khi tiêu chí được xác định, có thể dùng TDD cho các thành phần có hành vi rõ. Ví dụ, test kiểm tra API trả mã lỗi khi vượt giới hạn kích thước; load test xác minh độ trễ dưới tải; review bảo mật xác minh ranh giới tin cậy. Không nên ép một loại kiểm thử trả lời tất cả câu hỏi.

## Chọn đúng tầng kiểm thử

Một chiến lược cân bằng thường có nhiều tầng:

| Tầng | Mục đích | Ví dụ |
|---|---|---|
| Unit test | Kiểm tra logic nhỏ, quy tắc miền và trạng thái | Tính phí, validation, retry policy |
| Component test | Kiểm tra một thành phần với phụ thuộc được kiểm soát | Form, view model, handler |
| Contract test | Xác minh thỏa thuận giữa các thành phần | Consumer/provider, nhiều adapter cùng cổng |
| Integration test | Kiểm tra tương tác với hạ tầng thật | Database, broker, HTTP adapter |
| End-to-end test | Kiểm tra luồng quan trọng từ góc nhìn người dùng | Hoàn tất checkout |
| Exploratory/usability test | Khám phá vấn đề chưa thể diễn đạt đầy đủ bằng test tự động | Người dùng thử prototype hoặc luồng thật |
| Performance/security/resilience test | Đánh giá thuộc tính hệ thống dưới điều kiện cụ thể | Load test, penetration test, fault injection |

Không cần có cùng số lượng test ở mọi tầng. Unit test thường nhiều và nhanh; end-to-end test thường ít hơn, tập trung vào hành trình quan trọng. Nghiên cứu UX và thử nghiệm chuyên biệt được tổ chức theo câu hỏi, rủi ro và vòng đời sản phẩm.

## Kết hợp bằng chứng định tính và định lượng

Không phải mọi chất lượng đều có thể rút gọn thành một con số. Tỷ lệ hoàn thành nhiệm vụ, thời gian xử lý hoặc độ trễ có thể hữu ích, nhưng cần hiểu ngữ cảnh và giới hạn của phép đo.

- **Định tính:** quan sát người dùng, phỏng vấn, phản hồi, review chuyên gia và phân tích tình huống.
- **Định lượng:** tỷ lệ hoàn thành, thời gian, lỗi, độ trễ, thông lượng, availability và số lần retry.
- **Tự động:** unit, integration, contract, end-to-end, load hoặc security scanning.
- **Thủ công/chuyên môn:** usability review, accessibility audit, threat modeling và exploratory testing.

Một chỉ số tốt cần có định nghĩa, mẫu đo, điều kiện và cách diễn giải. Ví dụ, thời gian hoàn thành nhiệm vụ chỉ có ý nghĩa khi nhóm biết người tham gia là ai, nhiệm vụ nào được giao và lỗi nào được tính. P95 latency cần gắn với tải, môi trường và khoảng thời gian đo. Không so sánh các kết quả thu được trong điều kiện khác nhau mà không giải thích.

## Những sai lầm thường gặp

- **Ép mọi yêu cầu thành test ngay lập tức:** yêu cầu chưa rõ khiến test mã hóa giả định chưa được xác minh. Khám phá và làm rõ bằng ví dụ trước.
- **Coi test xanh là bằng chứng UX tốt:** test chỉ xác nhận hành vi đã viết. Dùng usability testing và nghiên cứu người dùng cho trải nghiệm thực tế.
- **Dùng screenshot test thay cho đánh giá thiết kế:** hình ảnh giống nhau không chứng minh luồng dễ hiểu. Kết hợp visual regression với đánh giá người dùng.
- **Dùng unit test để kết luận hiệu năng production:** môi trường và tải khác nhau. Dùng benchmark/load test đại diện.
- **Dùng coverage làm thước đo bảo mật:** coverage không chứng minh chống được tấn công. Kết hợp threat modeling và security assessment.
- **Chỉ kiểm tra lỗi riêng lẻ mà bỏ qua tương tác hệ thống:** các thành phần có thể thất bại cùng nhau. Dùng integration test và fault injection.
- **Đặt ngưỡng thời gian quá chặt trong unit test:** test flaky trên CI. Đưa hiệu năng vào benchmark chuyên biệt.
- **Viết test trước khi hiểu miền:** kỳ vọng có thể sai và trở thành đặc tả giả. Thảo luận với người sở hữu nghiệp vụ.
- **Prototype trở thành production mà không được đánh giá:** mã thử nghiệm thiếu các thuộc tính vận hành. Tách kết quả học tập khỏi triển khai thật.
- **Quá nhiều end-to-end test:** suite chậm và mong manh. Đẩy logic xuống unit/component test và giữ E2E cho hành trình quan trọng.
- **Bỏ qua người dùng có nhu cầu tiếp cận khác nhau:** giao diện có thể hoạt động bằng chuột nhưng không dùng được bằng bàn phím hoặc trình đọc màn hình. Kết hợp kiểm tra tự động và audit thủ công.

## Quy trình kết hợp khám phá với TDD

Một vòng làm việc có thể tổ chức như sau:

1. **Khám phá vấn đề:** hiểu người dùng, bối cảnh, rủi ro và mục tiêu sản phẩm.
2. **Làm rõ yêu cầu:** dùng quy tắc, ví dụ, câu hỏi và giả định để xác định phần đã biết.
3. **Chọn phương pháp học:** phỏng vấn, prototype, spike, benchmark sơ bộ hoặc đánh giá chuyên môn cho phần còn chưa rõ.
4. **Xác định tiêu chí:** chuyển kết quả học được thành hành vi hoặc thuộc tính có thể quan sát/đo lường.
5. **Chọn tầng kiểm thử:** unit, component, contract, integration, E2E hoặc đánh giá chuyên biệt.
6. **Thực hiện TDD cho hành vi rõ:** Red, Green, Refactor với ví dụ nhỏ.
7. **Xác minh chất lượng còn lại:** chạy usability, performance, security, accessibility hoặc resilience assessment theo rủi ro.
8. **Học và điều chỉnh:** cập nhật yêu cầu, test và quyết định khi có bằng chứng mới.

Quy trình không nhất thiết tuyến tính. Usability test có thể làm thay đổi yêu cầu; benchmark có thể dẫn tới thay đổi kiến trúc; integration test có thể phát hiện hợp đồng chưa đầy đủ. Khi hiểu biết thay đổi, hãy cập nhật test để phản ánh hợp đồng mới, thay vì giữ test chỉ vì nó đã tồn tại.

## Checklist quyết định khi nào dùng TDD

- [ ] Hành vi hoặc quy tắc đã đủ rõ để mô tả bằng đầu vào, hành động và kết quả.
- [ ] Người sở hữu nghiệp vụ đã xác nhận các giả định quan trọng.
- [ ] Giá trị biên và trường hợp lỗi có thể được nêu cụ thể.
- [ ] Test có thể quan sát kết quả ở đúng ranh giới.
- [ ] Nếu yêu cầu UX còn mở, đã có kế hoạch nghiên cứu hoặc prototype phù hợp.
- [ ] Nếu thuộc tính hệ thống quan trọng, đã xác định chỉ số, điều kiện đo và môi trường.
- [ ] Đã chọn tầng kiểm thử phù hợp với rủi ro.
- [ ] Test tự động không bị dùng để thay thế đánh giá chuyên môn cần thiết.
- [ ] Kết quả từ usability, benchmark, security review hoặc fault injection được chuyển thành hành vi/tiêu chí có thể bảo vệ khi phù hợp.
- [ ] Các giả định chưa được xác minh được ghi nhận và có người theo dõi.

## Kết luận

TDD phát huy hiệu quả khi hành vi mong đợi đủ rõ để kiểm tra, nhưng không tự khám phá nhu cầu người dùng, đánh giá thiết kế UX hay chứng minh mọi thuộc tính hệ thống. Với trải nghiệm người dùng, hãy kết hợp nghiên cứu, prototype và usability testing; với hiệu năng, bảo mật, độ tin cậy và khả năng phục hồi, hãy dùng phép đo và kiểm thử chuyên biệt ở môi trường phù hợp. Khi yêu cầu còn mơ hồ, làm rõ bằng ví dụ, câu hỏi và thử nghiệm trước khi cố định kỳ vọng trong test. Sau khi có bằng chứng và tiêu chí đủ rõ, đưa chúng vào Red–Green–Refactor để bảo vệ hành vi đã được xác nhận và tiếp tục cải thiện thiết kế an toàn.
