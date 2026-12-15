# Cân bằng thiết kế tiến hóa với quyết định kiến trúc cần có sớm

Test-Driven Development (TDD) giúp thiết kế phần mềm tiến hóa từ những hành vi nhỏ đã được kiểm chứng. Mỗi vòng Red–Green–Refactor bổ sung một yêu cầu, làm rõ trách nhiệm và cho phép cải thiện cấu trúc khi có bằng chứng mới. Cách làm này giảm nhu cầu dự đoán mọi chi tiết ngay từ đầu.

Tuy nhiên, không phải mọi quyết định đều có thể hoãn đến khi một test nhỏ buộc ta phải chọn. Một số quyết định kiến trúc ảnh hưởng đến nhiều thành phần, dữ liệu, bảo mật, khả năng vận hành hoặc chi phí thay đổi về sau. Nếu bỏ qua chúng, nhóm có thể xây nhiều chức năng trên một nền tảng khó thay thế.

Thiết kế tốt cần kết hợp hai nhịp: **để chi tiết nội bộ tiến hóa qua TDD, đồng thời xác định sớm những ràng buộc kiến trúc có chi phí đảo ngược cao**. Quyết định sớm không có nghĩa là thiết kế toàn bộ hệ thống từ đầu; thiết kế tiến hóa cũng không có nghĩa là trì hoãn mọi lựa chọn quan trọng.

## 1. Thiết kế tiến hóa và quyết định kiến trúc giải quyết hai loại vấn đề

Thiết kế tiến hóa tập trung vào cách tổ chức mã và trách nhiệm bên trong một phạm vi có thể kiểm tra nhanh. Ví dụ:

- Một phương thức có nên được tách thành hai phương thức nhỏ hơn không?
- Quy tắc tính giá nên nằm trong Cart hay một đối tượng Pricing riêng?
- Một đoạn mã trùng lặp có nên được trích xuất thành hàm dùng chung không?
- Tên lớp và API nội bộ nào thể hiện rõ nhất ý nghĩa nghiệp vụ?

Những lựa chọn này thường có thể thay đổi bằng một refactor nhỏ, miễn là giao diện cần giữ ổn định đã được xác định và test bảo vệ hành vi.

Quyết định kiến trúc tác động đến cấu trúc lớn hơn hoặc ranh giới giữa các thành phần:

- Dữ liệu nào thuộc quyền sở hữu của dịch vụ hoặc module nào?
- Các thành phần giao tiếp đồng bộ hay qua thông điệp?
- Giao dịch và tính nhất quán được bảo đảm ở ranh giới nào?
- Hệ thống triển khai thành một ứng dụng hay nhiều đơn vị độc lập?
- Cách xác thực, phân quyền, lưu vết và bảo vệ dữ liệu được áp dụng ra sao?
- Hệ thống phải đáp ứng yêu cầu về độ trễ, tải, tính sẵn sàng và phục hồi nào?

Những quyết định này có thể ảnh hưởng đến nhiều nhóm, dữ liệu đã lưu, hợp đồng tích hợp và quy trình vận hành. Đổi chúng sau khi hệ thống đã chạy thực tế thường tốn kém hơn đổi tên một phương thức.

Hai cách tiếp cận không loại trừ nhau. Một kiến trúc có thể xác định các module, ranh giới dữ liệu và quy tắc phụ thuộc, trong khi từng module vẫn phát triển thiết kế nội bộ bằng TDD.

## 2. Không phải quyết định nào cũng cần chốt sớm

Thời điểm quyết định nên phụ thuộc vào tác động và khả năng đảo ngược, không chỉ vào việc một lựa chọn có vẻ quan trọng hay phổ biến.

| Loại quyết định | Ví dụ | Cách xử lý thường phù hợp |
|---|---|---|
| Dễ đảo ngược, tác động cục bộ | Tên phương thức, trích xuất lớp, cấu trúc collection nội bộ | Hoãn cho đến khi test và mã cho thấy nhu cầu |
| Dễ đảo ngược, tác động rộng | Quy ước định dạng mã, cách tổ chức test, quy tắc đặt tên module | Thống nhất sớm nếu giúp cộng tác, nhưng giữ khả năng điều chỉnh |
| Khó đảo ngược, tác động cục bộ | Định dạng dữ liệu lưu lâu dài của một thành phần | Kiểm tra yêu cầu migration và tương thích trước khi chọn |
| Khó đảo ngược, tác động rộng | Quyền sở hữu dữ liệu, giao thức tích hợp công khai, mô hình bảo mật, topology triển khai | Cần phân tích và quyết định trước khi nhiều thành phần phụ thuộc vào lựa chọn đó |

Có thể dùng hai câu hỏi để định hướng:

1. Nếu chọn sai, phạm vi ảnh hưởng lớn đến đâu?
2. Sau khi lựa chọn được sử dụng rộng rãi hoặc dữ liệu đã được tạo ra, chi phí đổi sang phương án khác là bao nhiêu?

Một quyết định có tác động lớn nhưng dễ đảo ngược có thể được thử nghiệm sớm. Một quyết định khó đảo ngược nhưng chưa có bằng chứng cần thiết nên được nghiên cứu bằng prototype hoặc spike có giới hạn trước khi chốt.

Không cần quyết định mọi thứ ngay khi khởi động dự án. Chỉ cần nhận diện các lựa chọn có thể tạo ra ràng buộc lâu dài, xác định thời điểm chúng phải được giải quyết và ghi rõ điều gì còn chưa biết.

## 3. Nhận diện quyết định kiến trúc cần có sớm

Có một số nhóm câu hỏi nên được xem xét trước khi xây nhiều chức năng phụ thuộc vào chúng.

### Ranh giới và quyền sở hữu dữ liệu

Nếu hai module cùng sửa một nguồn dữ liệu mà không có quy tắc rõ ràng, thay đổi sau này dễ gây xung đột. Hãy xác định module nào sở hữu dữ liệu, module khác truy cập qua giao diện nào và ai chịu trách nhiệm về tính hợp lệ.

Ranh giới này không nhất thiết đòi hỏi tách thành microservice. Một ứng dụng nguyên khối có module rõ ràng vẫn có thể thực thi quyền sở hữu dữ liệu và hướng phụ thuộc.

### Tính nhất quán và giao dịch

Các thao tác như trừ tồn kho, giữ chỗ, ghi nhận thanh toán hoặc tạo đơn hàng có thể cần nhiều thay đổi cùng thành công hoặc cùng được hoàn tác. Cần hiểu ranh giới nguyên tử và mức nhất quán mà nghiệp vụ yêu cầu.

Nếu một quy trình trải qua nhiều hệ thống, giao dịch cơ sở dữ liệu cục bộ không tự động bảo đảm tất cả bước cùng thành công. Có thể cần cơ chế bù trừ, trạng thái trung gian, outbox hoặc quy trình điều phối. Chọn giải pháp sau khi hiểu yêu cầu nhất quán và khả năng lỗi, không chỉ vì một mẫu kiến trúc đang phổ biến.

### Bảo mật và dữ liệu nhạy cảm

Xác thực, phân quyền, phân tách tenant, mã hóa, lưu vết truy cập và thời hạn lưu giữ dữ liệu thường ảnh hưởng đến mô hình dữ liệu và API. Nếu đợi đến khi chức năng hoàn chỉnh mới thêm các ràng buộc này, nhóm có thể phải sửa nhiều lớp và dữ liệu đã lưu.

Hãy xác định loại dữ liệu, người được phép truy cập, mục đích sử dụng và yêu cầu lưu giữ ngay khi mô hình nghiệp vụ được hình thành.

### Tích hợp và hợp đồng bên ngoài

Một API công khai, định dạng sự kiện hoặc giao thức với đối tác có thể được nhiều bên phụ thuộc. Cần thống nhất cách định danh, phiên bản, xử lý lỗi, timeout, retry và khả năng tương thích trước khi phát hành rộng.

Bên trong một module, tên phương thức có thể thay đổi tự do hơn. Ở ranh giới tích hợp, mọi thay đổi cần xem xét tác động đến bên gọi.

### Yêu cầu chất lượng và vận hành

Độ trễ, thông lượng, tính sẵn sàng, khả năng phục hồi, khả năng quan sát và chi phí vận hành có thể quyết định kiến trúc. Một hệ thống nội bộ vài chục người dùng có thể có lựa chọn phù hợp khác với hệ thống giao dịch công khai chịu tải cao.

Hãy mô tả yêu cầu bằng tình huống đo được, ví dụ: thời gian phản hồi mục tiêu ở tải dự kiến, thời gian khôi phục sau sự cố hoặc lượng dữ liệu cần lưu. Các con số chưa được xác nhận cần được đánh dấu là giả định để kiểm tra, không coi là sự thật.

## 4. Dùng TDD để phát triển bên trong ranh giới kiến trúc

Khi các ranh giới quan trọng đã được xác định, TDD giúp phát triển phần bên trong mà không cần khóa trước toàn bộ thiết kế.

Một cách tổ chức phổ biến:

- **Domain:** chứa quy tắc nghiệp vụ và mô hình cốt lõi.
- **Application:** điều phối các ca sử dụng và gọi các cổng phụ thuộc.
- **Infrastructure:** triển khai cổng bằng cơ sở dữ liệu, hàng đợi hoặc dịch vụ bên ngoài.
- **Interface/API:** nhận yêu cầu, xác thực đầu vào và chuyển kết quả cho bên gọi.

Đây chỉ là một cách phân lớp tham khảo. Dự án có thể dùng cấu trúc khác, miễn là trách nhiệm và hướng phụ thuộc rõ ràng.

TDD có thể dẫn dắt thiết kế từng lớp:

1. Viết test cho quy tắc nghiệp vụ độc lập.
2. Tạo phần triển khai tối thiểu để test đạt.
3. Dùng fake hoặc stub để cô lập phụ thuộc.
4. Refactor bên trong module khi test vẫn bảo vệ hành vi.
5. Viết test tích hợp cho các ranh giới cần xác minh với hạ tầng thật.

Ví dụ, quy tắc “không thể giữ số lượng hàng lớn hơn tồn kho” có thể được kiểm tra nhanh bằng unit test trên đối tượng domain. Nhưng việc bảo đảm hai yêu cầu đồng thời không cùng giữ một lượng hàng cuối cùng cần kiểm thử tích hợp với cơ chế cập nhật hoặc khóa thực tế của kho dữ liệu. Mỗi tầng test trả lời một câu hỏi khác nhau.

## 5. Ví dụ: thiết kế chức năng giữ hàng trong kho

Giả sử sản phẩm cần cho phép khách hàng giữ hàng trước khi thanh toán. Một số quy tắc nghiệp vụ đã rõ:

- Số lượng yêu cầu phải là số nguyên dương.
- Kho không được giữ vượt số lượng khả dụng.
- Giữ hàng thành công phải ghi nhận lượt giữ và giảm lượng khả dụng.
- Yêu cầu bị từ chối không được làm thay đổi tồn kho.

TDD có thể bắt đầu bằng test cho một yêu cầu giữ hàng đơn giản:

~~~java
@Test
void reservesRequestedQuantityWhenStockIsAvailable() {
    Stock stock = new Stock(8);

    boolean accepted = stock.reserve(3);

    assertAll(
        () -> assertTrue(accepted),
        () -> assertEquals(5, stock.available())
    );
}
~~~

Test này giúp phát triển API của đối tượng Stock và quy tắc trong bộ nhớ. Các ca tiếp theo có thể kiểm tra giữ toàn bộ lượng còn lại, thiếu hàng và đầu vào không hợp lệ.

Nhưng trước khi triển khai đầy đủ tính năng, nhóm cần trả lời một số câu hỏi kiến trúc:

- Tồn kho có một nguồn dữ liệu có thẩm quyền nào?
- Nếu hai yêu cầu đến đồng thời, thao tác giữ hàng được bảo đảm nguyên tử ra sao?
- Lượt giữ hàng hết hạn được giải phóng bằng cơ chế nào?
- Khi dịch vụ đơn hàng hoặc thanh toán không phản hồi, trạng thái giữ hàng được xử lý thế nào?
- Có cần gửi sự kiện cho hệ thống khác sau khi giữ thành công không?
- Nếu có, sự kiện được phát ra bảo đảm cùng với thay đổi tồn kho bằng cách nào?

Những câu hỏi này ảnh hưởng đến dữ liệu, giao dịch và tương tác giữa các thành phần. Chúng cần được phân tích trước khi nhiều chức năng dựa vào một mô hình không phù hợp.

### Một lựa chọn ban đầu có thể vừa đủ

Với sản phẩm nhỏ, nhóm có thể chọn một ứng dụng modular monolith:

- Module Inventory sở hữu dữ liệu tồn kho.
- Module Order gửi yêu cầu qua giao diện công khai của Inventory.
- Cập nhật số lượng và tạo bản ghi giữ hàng nằm trong một giao dịch phù hợp.
- Quy tắc nghiệp vụ nằm trong domain và được kiểm tra bằng JUnit.
- Kiểm thử tích hợp xác minh tính nguyên tử và tranh chấp cập nhật với cơ sở dữ liệu thực.

Cấu trúc này tạo ranh giới rõ mà chưa cần vận hành nhiều dịch vụ độc lập. Nếu sau này có lý do tách Inventory thành dịch vụ riêng, giao diện module và quyền sở hữu dữ liệu đã là điểm bắt đầu để thực hiện.

Đây là một phương án minh họa, không phải kiến trúc mặc định cho mọi sản phẩm. Nếu yêu cầu về tải, triển khai độc lập, cách ly lỗi hoặc quyền sở hữu tổ chức khác nhau, nhóm cần đánh giá lại lựa chọn.

## 6. Ghi lại quyết định bằng ADR

Quyết định kiến trúc quan trọng nên được ghi lại để nhóm hiểu bối cảnh và hệ quả khi xem xét sau này. Có thể dùng Architecture Decision Record (ADR) ngắn gọn.

Một ADR thường có:

- **Tiêu đề và trạng thái:** đề cập quyết định nào, đang đề xuất, đã chấp thuận hay bị thay thế.
- **Bối cảnh:** vấn đề, yêu cầu chất lượng, ràng buộc và giả định.
- **Các phương án:** những lựa chọn thực tế đã cân nhắc.
- **Quyết định:** phương án được chọn và lý do.
- **Hệ quả:** lợi ích, chi phí, rủi ro và những điều phải chấp nhận.
- **Bằng chứng hoặc cách kiểm chứng:** prototype, benchmark, test tích hợp hoặc dữ liệu vận hành.
- **Điều kiện xem xét lại:** sự kiện nào sẽ khiến nhóm mở lại quyết định.

Ví dụ ADR rút gọn:

~~~text
Tiêu đề: Giữ module tồn kho trong ứng dụng modular monolith

Trạng thái: Đã chấp thuận

Bối cảnh:
Sản phẩm hiện có một nhóm phát triển và một nguồn dữ liệu tồn kho.
Nghiệp vụ cần cập nhật số lượng và ghi nhận lượt giữ trong cùng
một giao dịch. Chưa có yêu cầu triển khai độc lập cho module này.

Phương án:
1. Modular monolith với module Inventory sở hữu dữ liệu.
2. Tách Inventory thành một dịch vụ riêng ngay từ đầu.

Quyết định:
Chọn modular monolith và định nghĩa giao diện công khai cho Inventory.

Hệ quả:
Giảm chi phí triển khai và vận hành ban đầu; cần giữ kỷ luật
phụ thuộc module và không cho module khác ghi trực tiếp dữ liệu
Inventory.

Kiểm chứng:
Unit test cho quy tắc giữ hàng; integration test cho giao dịch
và hai yêu cầu cập nhật đồng thời.

Xem xét lại khi:
Có nhu cầu triển khai độc lập, tải hoặc yêu cầu cách ly lỗi
vượt khả năng của cấu trúc hiện tại.
~~~

ADR không phải tài liệu để bảo vệ một lựa chọn mãi mãi. Nó ghi lại vì sao nhóm chọn phương án tại thời điểm đó, những điều đã đánh đổi và tín hiệu nào cho thấy cần xem xét lại.

## 7. Kiểm chứng ràng buộc kiến trúc bằng test

Kiến trúc không chỉ nên nằm trong tài liệu. Những quy tắc có thể kiểm tra tự động nên được bảo vệ bằng test ở mức phù hợp.

### Unit test cho quy tắc domain

Kiểm tra các điều kiện nghiệp vụ nhỏ và nhanh, chẳng hạn số lượng giữ phải dương và không vượt lượng khả dụng. Các test này giúp thiết kế domain tiến hóa theo hành vi.

### Integration test cho ranh giới kỹ thuật

Kiểm tra giao dịch, tính nguyên tử, ràng buộc dữ liệu, xử lý lỗi kết nối và hành vi của adapter với hệ thống thật. Dùng fake repository không thể chứng minh cơ sở dữ liệu thực thi đúng khóa hoặc mức cô lập giao dịch.

### Contract test cho giao tiếp

Nếu hai module hoặc dịch vụ giao tiếp qua API hay sự kiện, contract test giúp xác nhận schema, mã trạng thái, phiên bản và cách xử lý lỗi tương thích giữa bên cung cấp và bên sử dụng.

### Architecture test cho hướng phụ thuộc

Có thể dùng công cụ như ArchUnit trong Java để bảo vệ quy tắc package. Ví dụ, domain không được phụ thuộc trực tiếp vào infrastructure:

~~~java
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.example")
class ArchitectureTest {

    @ArchTest
    static final ArchRule domainMustNotDependOnInfrastructure =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAPackage("..infrastructure..");
}
~~~

Quy tắc cụ thể cần khớp cấu trúc package của dự án. Test kiến trúc giúp ngăn một thay đổi nhỏ vô tình tạo phụ thuộc xuyên lớp. Chỉ nên kiểm tra các ràng buộc có ý nghĩa; quá nhiều quy tắc máy móc có thể cản trở thay đổi hợp lý.

### Kiểm thử hiệu năng và khả năng phục hồi

Nếu yêu cầu chất lượng có ngưỡng cụ thể, hãy bổ sung benchmark hoặc load test ở môi trường phù hợp. Kiểm tra timeout, retry, circuit breaker và phục hồi dữ liệu khi các phụ thuộc gặp lỗi. Unit test đơn lẻ không thể chứng minh hệ thống đáp ứng tải thực tế.

## 8. Giữ khả năng thay đổi bằng các điểm nối rõ ràng

Ngay cả quyết định cần có sớm cũng nên được thiết kế để có thể xem xét lại. Một số kỹ thuật giúp giữ lựa chọn mở:

- Dùng interface hoặc port tại ranh giới thật sự cần thay thế, không tạo abstraction cho mọi lớp.
- Đặt quyền sở hữu dữ liệu rõ ràng để module khác không truy cập trực tiếp cấu trúc nội bộ.
- Dùng adapter để cô lập thư viện hoặc dịch vụ bên ngoài.
- Phiên bản hóa hợp đồng API và sự kiện khi có nhiều bên sử dụng.
- Tách cấu hình môi trường khỏi logic nghiệp vụ.
- Có migration và chiến lược tương thích cho thay đổi schema.
- Đặt quan sát và log tại ranh giới để có bằng chứng khi đánh giá kiến trúc.

Mục tiêu là giảm phạm vi ảnh hưởng khi cần đổi một quyết định. Một seam tốt cho phép thay implementation mà không buộc mọi module biết chi tiết bên trong của nhau.

Tuy nhiên, mỗi interface, adapter hoặc abstraction cũng có chi phí. Chỉ tạo điểm nối khi có ranh giới thay đổi thực tế, yêu cầu kiểm thử hoặc nhu cầu cô lập phụ thuộc. Không cần xây một framework mở rộng cho mọi khả năng có thể xảy ra.

## 9. Dùng spike để giảm bất định trước khi chốt

Khi quyết định quan trọng nhưng nhóm chưa đủ dữ liệu, hãy thực hiện một spike có giới hạn thời gian. Spike là một thử nghiệm nhằm trả lời câu hỏi kỹ thuật cụ thể; mã của nó có thể chỉ là prototype và không nhất thiết được đưa vào sản phẩm.

Ví dụ:

- Đo xem một truy vấn có đáp ứng thời gian phản hồi mục tiêu ở tải dự kiến không.
- Thử cơ chế giao dịch để xác nhận hai yêu cầu giữ hàng đồng thời không làm tồn kho âm.
- Kiểm tra một nhà cung cấp có hỗ trợ webhook và cơ chế retry cần thiết không.
- Thử migration trên bản sao dữ liệu để ước lượng thời gian và rủi ro.
- Đánh giá cách xác thực và phân quyền phù hợp với mô hình tenant.

Một spike tốt phải có câu hỏi, phạm vi, thời hạn và tiêu chí kết luận. Không nên biến spike thành một dự án song song kéo dài hoặc dùng prototype chưa kiểm chứng làm nền tảng sản xuất.

Sau spike, ghi lại kết quả, cập nhật ADR và quyết định tiếp tục, đổi phương án hay chấp nhận rủi ro còn lại.

## 10. Quy trình cân bằng thiết kế tiến hóa và kiến trúc

Có thể áp dụng quy trình sau trong mỗi giai đoạn phát triển:

1. **Làm rõ hành vi và yêu cầu chất lượng.** Viết ví dụ nghiệp vụ, xác định dữ liệu, tải, độ trễ, bảo mật và các điều kiện vận hành có liên quan.
2. **Nhận diện quyết định có chi phí đảo ngược cao.** Xem xét quyền sở hữu dữ liệu, giao dịch, ranh giới module, API, bảo mật và triển khai.
3. **Tách giả định khỏi quyết định đã xác nhận.** Ghi rõ phần nào còn chưa biết và dùng spike khi cần bằng chứng.
4. **Chọn ranh giới tối thiểu đủ bảo vệ hệ thống.** Xác định module, giao diện và hướng phụ thuộc cần thiết.
5. **Phát triển bên trong bằng TDD.** Viết test nhỏ, chạy Red, triển khai Green và refactor.
6. **Kiểm tra ranh giới ở tầng phù hợp.** Dùng unit, integration, contract, architecture và performance test theo câu hỏi cần trả lời.
7. **Theo dõi bằng chứng thực tế.** Khi tải, dữ liệu hoặc yêu cầu thay đổi, xem lại ADR và điều chỉnh kiến trúc có chủ đích.

~~~mermaid
flowchart TD
    A["Yêu cầu và ví dụ nghiệp vụ"] --> B["Nhận diện quyết định kiến trúc"]
    B --> C{"Chi phí đảo ngược cao?"}
    C -- "Không" --> D["Để thiết kế tiến hóa qua TDD"]
    C -- "Có" --> E["Phân tích lựa chọn hoặc làm spike"]
    E --> F["Ghi ADR và ranh giới cần bảo vệ"]
    F --> D
    D --> G["Red - Green - Refactor"]
    G --> H["Unit / Integration / Contract / Architecture tests"]
    H --> I{"Yêu cầu hoặc bằng chứng thay đổi?"}
    I -- "Không" --> G
    I -- "Có" --> B
~~~

Quy trình này không phải cổng phê duyệt nặng nề cho mọi thay đổi. Một đổi tên biến không cần ADR. Một quyết định về quyền sở hữu dữ liệu hoặc giao thức công khai có thể cần phân tích và ghi nhận vì tác động của nó vượt xa một lớp mã.

## 11. Những cực đoan cần tránh

**Thiết kế trước toàn bộ hệ thống.** Khi nhóm cố dự đoán mọi lớp, interface, service và tình huống tương lai, nhiều quyết định được đưa ra khi chưa có bằng chứng. Kết quả có thể là abstraction dư thừa và thiết kế khó thay đổi. Hãy giới hạn kiến trúc ban đầu ở những ràng buộc cần thiết để đáp ứng yêu cầu đã biết.

**Không quyết định gì cho đến khi có test thất bại.** TDD không thể tự phát hiện mọi rủi ro về quyền sở hữu dữ liệu, tuân thủ, triển khai, khôi phục hoặc hợp đồng đối tác. Những vấn đề này cần được phân tích ở cấp hệ thống.

**Tách microservice chỉ để có ranh giới.** Một module có thể có ranh giới rõ ngay trong một ứng dụng. Tách dịch vụ kéo theo giao tiếp mạng, triển khai, quan sát, bảo mật và xử lý lỗi phân tán. Chỉ chọn khi lợi ích cụ thể xứng đáng với chi phí.

**Dùng interface cho mọi lớp.** Abstraction không tự động làm mã dễ thay đổi. Một interface không có nhiều implementation hoặc ranh giới thay thế thực tế có thể chỉ làm tăng mức gián tiếp.

**Ghi ADR nhưng không kiểm chứng.** Tài liệu không bảo đảm kiến trúc được thực thi. Hãy chuyển các quy tắc có thể kiểm tra thành architecture test, contract test hoặc kiểm tra trong CI.

**Coi quyết định kiến trúc là bất biến.** Yêu cầu, tải và môi trường vận hành thay đổi. ADR cần có trạng thái và điều kiện xem xét lại; kiến trúc cần được điều chỉnh khi bằng chứng mới đủ mạnh.

**Dùng TDD để thay thế kiểm thử hệ thống.** Unit test bảo vệ quy tắc nhỏ, nhưng không chứng minh giao dịch, bảo mật, hiệu năng hay khả năng phục hồi trong môi trường thật. Hãy chọn tầng kiểm thử theo rủi ro.

## 12. Checklist trước khi chốt một quyết định kiến trúc

Trước khi đưa một lựa chọn vào nền tảng của nhiều chức năng, hãy hỏi:

1. Vấn đề thực tế nào khiến nhóm cần quyết định này?
2. Yêu cầu chất lượng hoặc ràng buộc nào đang chi phối lựa chọn?
3. Ai sở hữu dữ liệu và hợp đồng liên quan?
4. Nếu lựa chọn sai, phạm vi ảnh hưởng và chi phí thay đổi là gì?
5. Có thể trì hoãn quyết định mà vẫn giữ được các lựa chọn mở không?
6. Có cần spike, benchmark hoặc prototype để giảm bất định không?
7. Hệ quả và phương án thay thế đã được ghi lại trong ADR chưa?
8. Có thể bảo vệ ranh giới bằng unit, integration, contract hoặc architecture test nào?
9. Dấu hiệu nào trong tương lai sẽ khiến nhóm xem xét lại quyết định?

Với một thay đổi nội bộ dễ đảo ngược, hãy để TDD và refactor dẫn dắt thiết kế. Với một quyết định có tác động rộng và chi phí thay thế cao, hãy làm rõ yêu cầu, thu thập bằng chứng và ghi lại lựa chọn trước khi nhiều thành phần phụ thuộc vào nó. Sau đó tiếp tục phát triển từng hành vi nhỏ bằng TDD và dùng kiểm thử phù hợp để bảo vệ các ranh giới đã chọn. Sự kết hợp này giúp kiến trúc đủ định hướng cho hiện tại mà vẫn giữ khả năng tiến hóa khi sản phẩm học được điều mới.

