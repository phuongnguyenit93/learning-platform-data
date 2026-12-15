# Đưa TDD vào nhóm bằng phạm vi thử nghiệm nhỏ và hướng dẫn tại chỗ

Đưa Test-Driven Development (TDD) vào một nhóm không chỉ là yêu cầu mọi người viết test trước khi viết mã. Nhóm cần hiểu vì sao thay đổi cách làm, chọn một phạm vi đủ nhỏ để thực hành, có người hướng dẫn ngay trong công việc và dành thời gian xem lại điều gì hiệu quả. Nếu áp dụng đồng loạt bằng một quy định cứng mà chưa có ví dụ thành công, TDD dễ bị xem như thủ tục làm chậm tiến độ. Nếu chỉ tổ chức một buổi giới thiệu lý thuyết rồi kỳ vọng mọi người tự thay đổi, kỹ năng thường không đi vào công việc hằng ngày.

Cách tiếp cận thực tế là bắt đầu bằng một pilot có ranh giới rõ, chọn một luồng nghiệp vụ phù hợp, cùng nhau thực hiện vài vòng Red–Green–Refactor và hỗ trợ người học ngay trên thay đổi thật. Sau pilot, nhóm đánh giá phản hồi, chất lượng ví dụ, tốc độ feedback và những trở ngại kỹ thuật trước khi quyết định mở rộng.

Trong mô-đun SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT, TDD được thực hành qua việc mô tả hành vi bằng test thất bại, viết mã tối thiểu để test xanh rồi refactor. Đưa cách làm này vào nhóm cần giữ đúng nhịp đó, đồng thời tôn trọng bối cảnh sản phẩm, kinh nghiệm thành viên và cấu trúc hiện có. Mục tiêu là giúp nhóm tạo được kiểm thử có ý nghĩa và thay đổi mã an toàn hơn, không phải đạt một tỷ lệ tuân thủ hình thức.

## Bắt đầu bằng vấn đề của nhóm

Trước khi chọn công cụ hoặc tổ chức workshop, hãy xác định vấn đề mà nhóm muốn cải thiện. TDD phù hợp khi nhóm thường gặp một hoặc nhiều tình huống:

- Quy tắc nghiệp vụ có nhiều trường hợp biên và dễ bị hiểu khác nhau.
- Sửa lỗi cũ thường làm hỏng hành vi ở nơi khác.
- Thành viên không chắc thay đổi nhỏ có làm sai hợp đồng hiện tại hay không.
- Logic thuần bị trộn với database, đồng hồ, mạng hoặc giao diện khiến kiểm thử khó viết.
- Review thường phát hiện thiếu tình huống hoặc yêu cầu người viết giải thích hành vi chưa rõ.
- Refactor bị trì hoãn vì nhóm thiếu lưới kiểm thử đáng tin cậy.

Hãy ghi lại một vài ví dụ cụ thể từ công việc gần đây. Chẳng hạn, nhóm từng sửa điều kiện miễn phí vận chuyển nhưng bỏ sót giá trị đúng tại ngưỡng; hoặc thay đổi quy tắc retry khiến tác vụ chạy thêm một lần ngoài giới hạn. Một vấn đề cụ thể giúp nhóm hiểu TDD sẽ hỗ trợ phần nào của công việc.

Không nên bắt đầu bằng khẩu hiệu “mọi dòng mã đều phải test trước”. Thay vào đó, diễn đạt mục tiêu theo kết quả mong muốn, ví dụ: “Với các quy tắc tính phí, nhóm muốn có ví dụ cho giá trị dưới, đúng tại và trên ngưỡng trước khi thay đổi triển khai.”

## Chọn phạm vi pilot nhỏ và có thể quan sát

Pilot là khoảng thử nghiệm có thời hạn và phạm vi rõ để nhóm học cách áp dụng TDD mà không làm thay đổi toàn bộ quy trình cùng lúc. Một pilot tốt đủ thực tế để tạo bài học, nhưng đủ nhỏ để người hướng dẫn theo sát và nhóm có thể đánh giá kết quả.

Nên chọn một phần công việc có các đặc điểm:

- Có hành vi nghiệp vụ hoặc quy tắc tương đối rõ.
- Có thể kiểm thử nhanh mà không cần nhiều hệ thống bên ngoài.
- Có đầu vào và kết quả quan sát được.
- Có người trong nhóm hiểu miền nghiệp vụ và có thể trả lời câu hỏi.
- Thay đổi có thể hoàn tất trong một hoặc vài vòng phát triển ngắn.
- Có thể so sánh cách làm trước và sau bằng bằng chứng cụ thể.

Ví dụ phù hợp là một policy tính phí, bộ chuyển trạng thái đơn hàng, bộ phân loại lỗi retry, phép tính hạn dùng hoặc một validator có quy tắc rõ. Những phần này thường cho phép bắt đầu bằng unit test và dữ liệu xác định.

Các phần sau thường không phù hợp làm pilot đầu tiên nếu nhóm chưa có kinh nghiệm:

- Một luồng end-to-end phụ thuộc nhiều dịch vụ và môi trường khó khởi động.
- Một đợt migration lớn hoặc thay đổi kiến trúc diện rộng.
- Mã legacy chưa có cách chạy test ổn định và không có người hiểu rõ hành vi hiện tại.
- Một tính năng đang có deadline khẩn cấp mà không có thời gian hỗ trợ học tập.
- Một vùng có yêu cầu bảo mật hoặc tuân thủ đặc biệt nhưng nhóm chưa chuẩn bị môi trường kiểm thử phù hợp.

Đây không phải danh sách cấm. Nhóm có thể áp dụng TDD ở những khu vực phức tạp sau khi đã có kinh nghiệm, công cụ và hỗ trợ phù hợp.

| Tiêu chí chọn pilot | Câu hỏi cần trả lời |
|---|---|
| Phạm vi | Có thể mô tả rõ phần nào nằm trong pilot và phần nào ngoài phạm vi không? |
| Hành vi | Có quy tắc hoặc kết quả quan sát được để viết ví dụ không? |
| Feedback | Test có thể chạy đủ nhanh để lặp nhiều vòng không? |
| Người hỗ trợ | Có người hướng dẫn và người hiểu nghiệp vụ tham gia không? |
| Rủi ro | Nếu thử cách làm mới, nhóm có thể hoàn tất hoặc quay về cách làm hiện tại mà không ảnh hưởng lớn không? |
| Đánh giá | Có bằng chứng nào cho thấy nhóm hiểu hành vi tốt hơn hoặc phát hiện lỗi sớm hơn không? |

## Thống nhất mục tiêu và thời hạn thử nghiệm

Trước khi bắt đầu, hãy thống nhất một mục tiêu học tập và một khoảng thời gian ngắn. Ví dụ, nhóm có thể chọn pilot kéo dài hai sprint hoặc ba tuần, áp dụng TDD cho một policy và một handler có phạm vi rõ.

Mục tiêu nên cụ thể và có thể quan sát:

- Thành viên có thể viết một test mô tả hành vi trước khi triển khai.
- Nhóm thực hiện được một vài vòng Red–Green–Refactor có ý thức.
- Test bao phủ các giá trị biên quan trọng của quy tắc pilot.
- Nhóm nhận diện được một phụ thuộc cần tách để kiểm thử nhanh.
- Thành viên có thể giải thích vì sao một assertion bảo vệ hợp đồng.
- Nhóm ghi lại trở ngại và điều chỉnh cách làm sau mỗi lần review.

Tránh mục tiêu kiểu “đạt 90% coverage trong pilot” hoặc “mọi commit đều phải có test trước”. Những con số này có thể tạo hành vi chạy theo chỉ tiêu thay vì học cách diễn đạt và bảo vệ hành vi. Nếu nhóm theo dõi coverage, hãy dùng nó như một tín hiệu bổ sung, không phải tiêu chí thành công duy nhất.

Ghi lại thời điểm bắt đầu, phạm vi, người tham gia, người hướng dẫn, mục tiêu và ngày đánh giá. Không cần lập một chương trình thay đổi lớn; một trang ngắn hoặc ghi chú trong ticket có thể đủ.

## Chọn người hướng dẫn và phân vai

Hướng dẫn tại chỗ hiệu quả nhất khi người học có thể hỏi ngay trong lúc viết test, đọc lỗi hoặc refactor. Người hướng dẫn không nhất thiết phải là quản lý; đó có thể là một developer có kinh nghiệm TDD, tech lead hoặc thành viên đã thực hành tốt.

Các vai trò nên rõ:

| Vai trò | Trách nhiệm |
|---|---|
| Người bảo trợ | Bảo đảm pilot có thời gian và không bị đánh giá chỉ bằng tốc độ giao việc ngắn hạn |
| Người hướng dẫn | Làm mẫu, đặt câu hỏi, giúp phân tích test và hỗ trợ gỡ vướng |
| Người thực hiện | Viết test, triển khai, refactor và chia sẻ điều học được |
| Người hiểu nghiệp vụ | Làm rõ quy tắc, ví dụ hợp lệ và kết quả mong đợi |
| Người review | Đánh giá hành vi được bảo vệ, chất lượng test và mức phụ thuộc vào triển khai |

Một người có thể đảm nhiệm nhiều vai trò trong nhóm nhỏ. Điều quan trọng là người viết test có thể nhận được phản hồi về cả tính đúng nghiệp vụ lẫn kỹ thuật kiểm thử.

Người hướng dẫn nên tránh cầm bàn phím làm thay toàn bộ. Hãy hỏi: “Hành vi nào cần được bảo vệ?”, “Đầu vào nhỏ nhất làm lộ quy tắc là gì?”, “Test này sẽ thất bại vì lý do nào?” và “Assertion nào chứng minh điều đó?”. Câu hỏi giúp người học tự hình thành cách suy nghĩ và áp dụng ở lần sau.

## Hướng dẫn một vòng Red–Green–Refactor ngay trên công việc

Ví dụ pilot là chính sách miễn phí vận chuyển khi tổng tiền hàng đủ điều kiện từ 500.000 đồng trở lên. Dưới ngưỡng, phí là 30.000 đồng. Nhóm cần thống nhất trước tổng tiền nào được tính vào ngưỡng và đơn vị tiền.

### Red: mô tả hành vi trước

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeePolicyTest {
    @Test
    void chargesStandardFeeBelowFreeShippingThreshold() {
        ShippingFeePolicy policy = new ShippingFeePolicy();

        long feeVnd = policy.feeFor(499_999L);

        assertEquals(30_000L, feeVnd);
    }
}
~~~

Chạy test và xác nhận nó thất bại vì lớp hoặc hành vi chưa tồn tại. Nếu test thất bại do dependency thiếu, cấu hình sai hoặc lỗi biên dịch ngoài dự kiến, đó chưa phải tín hiệu Red có ý nghĩa. Người hướng dẫn nên giúp nhóm phân biệt lỗi mong đợi với lỗi môi trường.

### Green: triển khai vừa đủ

~~~java
public final class ShippingFeePolicy {
    public long feeFor(long eligibleSubtotalVnd) {
        return eligibleSubtotalVnd >= 500_000L ? 0L : 30_000L;
    }
}
~~~

Chạy lại test và xác nhận xanh. Không cần thiết kế trước một framework policy tổng quát hoặc thêm abstraction chưa có nhu cầu.

### Refactor: cải thiện cấu trúc khi test đang xanh

Nhóm có thể làm rõ tên tham số, đưa ngưỡng thành hằng số hoặc bổ sung kiểu tiền nếu miền cần. Sau mỗi thay đổi, chạy lại test để xác nhận hành vi không đổi.

### Mở rộng bằng ví dụ tiếp theo

~~~java
@Test
void providesFreeShippingAtThreshold() {
    ShippingFeePolicy policy = new ShippingFeePolicy();

    assertEquals(0L, policy.feeFor(500_000L));
}

@Test
void providesFreeShippingAboveThreshold() {
    ShippingFeePolicy policy = new ShippingFeePolicy();

    assertEquals(0L, policy.feeFor(500_001L));
}
~~~

Người hướng dẫn có thể yêu cầu người học dự đoán test nào sẽ đỏ nếu đổi điều kiện lớn hơn hoặc bằng thành chỉ lớn hơn. Câu hỏi này giúp nhóm hiểu tại sao ví dụ đúng tại ngưỡng quan trọng hơn việc chỉ tăng số lượng test.

## Dùng pairing để truyền kỹ năng tại chỗ

Pair programming là cách hiệu quả để học TDD vì người viết và người quan sát có thể trao đổi liên tục. Trong một phiên:

- **Driver** thao tác bàn phím và viết test hoặc mã.
- **Navigator** theo dõi hành vi, đặt câu hỏi, xem xét ví dụ tiếp theo và nhắc giữ nhịp Red–Green–Refactor.
- Hai người đổi vai sau một khoảng ngắn hoặc sau một vòng TDD.

Ở giai đoạn đầu, có thể dùng nhịp đổi vai 10–15 phút, nhưng không cần biến thời gian thành quy định cứng. Hãy đổi vai đủ thường xuyên để cả hai đều thực hành.

Người hướng dẫn nên để người học tự viết phần lớn mã. Khi thấy một bước chưa rõ, hãy dừng và hỏi về đầu vào, kết quả hoặc lý do test đang xanh. Nếu người hướng dẫn luôn đưa ra đáp án và gõ thay, nhóm có thể hoàn thành ticket nhưng kỹ năng không được lan tỏa.

Pairing đặc biệt hữu ích khi:

- Người mới lần đầu viết test trước mã.
- Nhóm đang tách một phụ thuộc để có thể kiểm thử logic thuần.
- Một test thất bại khó hiểu hoặc có nhiều assertion.
- Cần thống nhất cách đặt tên và chọn dữ liệu.
- Một thành viên có kinh nghiệm muốn chia sẻ cách refactor an toàn.

## Tổ chức phiên thực hành ngắn và TDD dojo

Ngoài công việc thật, nhóm có thể tổ chức một phiên thực hành ngắn trên bài toán nhỏ, chẳng hạn tính phí, kiểm tra mật khẩu, phân loại khoảng thời gian hoặc xử lý giỏ hàng. TDD dojo giúp người tham gia tập trung vào nhịp làm việc mà không chịu áp lực giao tính năng.

Một phiên 45–60 phút có thể gồm:

1. 5 phút: giới thiệu quy tắc và ví dụ nghiệp vụ.
2. 10 phút: cùng viết test đầu tiên và quan sát Red.
3. 15 phút: triển khai Green và refactor.
4. 10 phút: đổi driver/navigator và thêm trường hợp biên.
5. 10 phút: thảo luận test nào bảo vệ hành vi tốt và điều gì còn khó.

Dojo nên tập trung vào một kỹ năng mỗi lần. Ví dụ, một phiên tập trung vào giá trị biên; phiên khác tập trung vào test double hoặc refactor test. Không nên cố dạy mọi annotation JUnit và mọi loại test double trong một buổi.

Một phiên dojo thành công không được đo bằng số dòng code hoặc ai giải xong trước. Hãy đánh giá xem người tham gia có hiểu vì sao test đỏ, vì sao triển khai là tối thiểu và refactor nào giữ nguyên hành vi hay không.

## Tích hợp TDD vào quy trình review và làm việc hằng ngày

Sau khi thành viên đã thực hành, đưa các câu hỏi TDD vào code review một cách nhẹ nhàng. Reviewer có thể hỏi:

- Test mô tả hành vi nào?
- Có ví dụ nào ở ranh giới quan trọng không?
- Assertion có xác nhận kết quả thuộc hợp đồng không?
- Test có thể chạy độc lập và phản hồi nhanh không?
- Có thể gọi logic trực tiếp thay vì phải chờ scheduler hoặc dịch vụ ngoài không?
- Refactor có giữ nguyên hành vi đã được test bảo vệ không?

Không yêu cầu mọi test phải có cùng cấu trúc hoặc số lượng assertion. Một test ngắn với một assertion đúng có thể tốt hơn một test lớn kiểm tra nhiều hành vi. Tập trung vào độ rõ và giá trị phát hiện sai lệch.

Nhóm có thể bổ sung một bước nhỏ trong quy trình phát triển: khi ticket thay đổi hành vi, người thực hiện nêu test nào mô tả hành vi mới hoặc lỗi được sửa. Điều này khuyến khích trao đổi về yêu cầu trước khi triển khai, nhưng không cần tạo biểu mẫu phức tạp.

## Xử lý mã legacy và vùng khó kiểm thử

Không phải phần mã nào cũng có thể áp dụng TDD ngay lập tức. Mã legacy có thể phụ thuộc nhiều singleton, database, file system, đồng hồ hệ thống hoặc API bên ngoài. Trong pilot, hãy chọn một đường đi nhỏ và dùng characterization test để ghi lại hành vi hiện tại trước khi refactor.

Một cách tiếp cận thận trọng:

1. Xác định đầu vào và kết quả có thể quan sát từ bên ngoài.
2. Viết characterization test cho hành vi đang tồn tại, kể cả hành vi chưa lý tưởng nhưng cần được hiểu.
3. Chạy test để xác nhận nó phản ánh đúng hệ thống hiện tại.
4. Tách một phụ thuộc tại ranh giới, ví dụ truyền Clock hoặc Repository qua constructor.
5. Viết test mới cho quy tắc cần thay đổi.
6. Refactor từng bước nhỏ và chạy lại test.

Nếu không thể kiểm thử một vùng mà không khởi động toàn bộ hệ thống, hãy ghi nhận đó là trở ngại kiến trúc. Không nên ép TDD bằng cách tạo nhiều mock cho mọi lớp nội bộ; việc này có thể làm test gắn chặt với cấu trúc hiện tại và khó refactor hơn.

## Chuẩn bị môi trường để feedback đủ nhanh

TDD cần chu kỳ chạy test ngắn. Nếu mỗi lần chạy mất nhiều phút, người viết dễ bỏ qua việc chạy test sau mỗi thay đổi nhỏ. Trước pilot, kiểm tra:

- Unit test có thể chạy riêng theo lớp hoặc package.
- IDE và build tool nhận đúng JUnit engine.
- Test không cần dịch vụ ngoài nếu hành vi đang kiểm tra không phụ thuộc chúng.
- Test data xác định và không dùng dữ liệu sản xuất.
- Đồng hồ, random và scheduler có thể điều khiển khi cần.
- CI chạy cùng bộ test và cung cấp thông báo lỗi rõ.
- Test không phụ thuộc thứ tự hoặc trạng thái dùng chung.

Nếu integration test chậm, tách chúng thành task hoặc suite riêng theo cấu hình dự án. Không loại bỏ kiểm thử tích hợp cần thiết; hãy giữ unit test nhanh cho nhịp TDD và chạy integration test ở điểm phù hợp trong pipeline.

## Đánh giá pilot bằng bằng chứng và phản hồi

Cuối pilot, nhóm nên xem cả kết quả kỹ thuật lẫn trải nghiệm làm việc. Một số tín hiệu hữu ích:

| Tín hiệu | Cách quan sát | Câu hỏi đánh giá |
|---|---|---|
| Độ rõ của yêu cầu | Xem test và trao đổi trong review | Ví dụ có giúp làm rõ quy tắc trước khi triển khai không? |
| Lỗi được phát hiện sớm | Xem lỗi do test phát hiện trong quá trình làm | Có sai lệch nào được tìm thấy trước khi tích hợp không? |
| Chất lượng test | Review dữ liệu, assertion và tính độc lập | Test có bảo vệ hành vi hay phụ thuộc chi tiết triển khai? |
| Tốc độ feedback | Đo thời gian chạy nhóm test thường dùng | Nhịp Red–Green có đủ nhanh để duy trì không? |
| Khả năng refactor | Xem một thay đổi cấu trúc có test bảo vệ | Nhóm có tự tin cải thiện thiết kế hơn không? |
| Mức độ tham gia | Thu thập phản hồi từ người thực hiện và reviewer | Ai cần thêm hướng dẫn hoặc môi trường tốt hơn? |
| Chi phí phối hợp | Ghi nhận thời gian pairing/review và trở ngại | Hỗ trợ tại chỗ có phù hợp với tải công việc không? |

Không nên kết luận chỉ dựa trên số lỗi production trong một pilot ngắn; số liệu đó có thể bị ảnh hưởng bởi quy mô thay đổi và nhiều yếu tố khác. Hãy kết hợp bằng chứng định lượng với ví dụ cụ thể và phản hồi của người tham gia.

### Câu hỏi retrospective

- Điều gì giúp viết test trước trở nên tự nhiên hơn?
- Bước nào trong Red–Green–Refactor thường bị bỏ qua?
- Có test nào khó đọc hoặc quá phụ thuộc triển khai không?
- Phần nào của codebase khiến feedback chậm?
- Người hướng dẫn đã hỗ trợ đúng lúc chưa?
- Quy ước hoặc công cụ nào cần thay đổi trước pilot tiếp theo?
- Có hành vi nào được phát hiện thiếu hoặc hiểu sai nhờ viết test trước không?

Hãy ghi lại tối đa vài hành động cải thiện có người phụ trách và thời điểm xem lại. Một danh sách dài không có người theo dõi thường không tạo thay đổi.

## Kế hoạch pilot mẫu trong ba tuần

Kế hoạch sau chỉ là ví dụ để nhóm điều chỉnh theo sprint và lịch làm việc:

| Thời gian | Hoạt động | Kết quả mong đợi |
|---|---|---|
| Trước pilot | Chọn policy/handler, thống nhất mục tiêu, chuẩn bị test runner và người hướng dẫn | Phạm vi, ví dụ và môi trường sẵn sàng |
| Tuần 1 | Pairing trên một hành vi nhỏ; người hướng dẫn làm mẫu một vòng Red–Green–Refactor | Thành viên thực hành được một vòng đầy đủ |
| Tuần 2 | Thành viên luân phiên driver/navigator trên thay đổi thật; review test cùng mã sản phẩm | TDD được áp dụng vào công việc thường ngày |
| Tuần 3 | Thành viên tự thực hiện, người hướng dẫn hỗ trợ khi cần; thu thập bằng chứng và phản hồi | Đánh giá mức tự chủ và trở ngại còn lại |
| Cuối tuần 3 | Retrospective, quyết định tiếp tục, điều chỉnh hoặc mở rộng | Quyết định dựa trên bài học của pilot |

Không cần buộc mọi ticket trong ba tuần phải dùng TDD. Chọn các thay đổi phù hợp với phạm vi thử nghiệm và ghi rõ lý do khi một thay đổi không phù hợp.

## Mở rộng sau pilot

Chỉ mở rộng khi nhóm đã có ví dụ thành công, hiểu được chi phí và có cách hỗ trợ thành viên mới. Có thể mở rộng theo từng bước:

1. Thêm một thành phần hoặc feature có đặc điểm tương tự pilot.
2. Ghép người đã thực hành với người chưa quen trong một số phiên pairing.
3. Chia sẻ test mẫu và bài học trong buổi kỹ thuật ngắn.
4. Bổ sung câu hỏi review giúp bảo vệ hành vi và tính độc lập của test.
5. Theo dõi thời gian feedback và trở ngại hạ tầng.
6. Định kỳ xem lại quy ước, bỏ những phần không còn hữu ích.

Không cần tuyên bố toàn tổ chức chuyển sang TDD vào một ngày cố định. Các nhóm có thể tiến triển theo nhịp khác nhau tùy loại sản phẩm, rủi ro và năng lực hiện tại. Mục tiêu chung là chia sẻ nguyên tắc và bài học, không áp đặt một cách làm giống hệt cho mọi bối cảnh.

## Những trở ngại thường gặp và cách hỗ trợ

| Trở ngại | Nguyên nhân có thể | Cách hỗ trợ |
|---|---|---|
| “Viết test trước làm chậm” | Chưa quen viết ví dụ nhỏ hoặc test setup quá nặng | Bắt đầu với một hành vi nhỏ, làm cho unit test chạy nhanh |
| Không biết viết test đầu tiên | Yêu cầu mơ hồ hoặc thành phần có quá nhiều trách nhiệm | Làm rõ một ví dụ đầu vào/kết quả cùng người hiểu nghiệp vụ |
| Test chỉ kiểm tra chi tiết nội bộ | Thiết kế khó quan sát hoặc người viết nhầm lẫn giữa mock và hợp đồng | Hỏi về kết quả công khai, dùng đối tượng miền thật khi phù hợp |
| Test đỏ vì môi trường | Phụ thuộc database, mạng, clock hoặc dữ liệu dùng chung | Tách adapter, dùng test double hoặc môi trường tích hợp xác định |
| Refactor làm hỏng test | Test gắn chặt cấu trúc hoặc thứ tự lời gọi nội bộ | Chuyển assertion về hành vi và kết quả thuộc hợp đồng |
| Người mới ngại hỏi | Pairing thiếu an toàn tâm lý hoặc review mang tính phán xét | Người hướng dẫn làm mẫu việc đặt câu hỏi và coi lỗi là cơ hội học |
| Pilot không có thời gian | Công việc giao hàng lấn hết thời gian học | Giới hạn phạm vi, dành thời gian rõ ràng và có người bảo trợ |
| Nhóm chạy theo coverage | Chỉ tiêu bị dùng thay cho chất lượng | Đánh giá ví dụ, assertion và khả năng phát hiện sai lệch |

Khi gặp phản đối, hãy hỏi điều gì đang làm người thực hiện khó áp dụng. Đôi khi vấn đề không phải thái độ mà là build quá chậm, code khó cô lập hoặc thiếu người hiểu miền. Cải thiện điều kiện làm việc thường hiệu quả hơn yêu cầu mọi người cố gắng thêm.

## Những sai lầm khi đưa TDD vào nhóm

- **Áp dụng đồng loạt ngay từ đầu:** nhóm chưa có kinh nghiệm và không có hỗ trợ. Bắt đầu bằng pilot nhỏ rồi mở rộng dựa trên kết quả.
- **Chỉ tổ chức một buổi đào tạo:** người học thiếu phản hồi khi áp dụng vào code thật. Kết hợp dojo với pairing và review tại chỗ.
- **Đo thành công bằng coverage hoặc số test:** dễ tạo kiểm thử yếu và chạy theo chỉ tiêu. Xem chất lượng hành vi, lỗi phát hiện và phản hồi của nhóm.
- **Người hướng dẫn làm thay:** người học không tự luyện kỹ năng. Luân phiên vai và để người học trực tiếp thao tác.
- **Chọn phạm vi quá phức tạp:** thời gian bị tiêu tốn vào hạ tầng thay vì học TDD. Chọn policy hoặc handler có feedback nhanh.
- **Bắt buộc test cho mọi thay đổi:** không phân biệt rủi ro và loại công việc. Dùng phán đoán và giải thích khi một thay đổi không phù hợp.
- **Dùng mock quá mức để cô lập:** test kiểm tra cấu trúc triển khai và cản refactor. Tách trách nhiệm, dùng fake ở ranh giới và kiểm tra hành vi.
- **Bỏ qua thời gian chạy test:** chu kỳ feedback chậm làm TDD khó duy trì. Đầu tư vào test runner và phân lớp unit/integration.
- **Không retrospective:** nhóm lặp lại cùng trở ngại. Ghi nhận bài học và chọn một vài cải thiện có người phụ trách.
- **Biến quy ước thành luật cứng:** thành viên tập trung vào hình thức thay vì hành vi. Giữ nguyên tắc chung, cho phép ngoại lệ có lý do.

## Checklist chuẩn bị và đánh giá pilot

- [ ] Nhóm đã xác định vấn đề cụ thể mà TDD cần giúp cải thiện.
- [ ] Phạm vi pilot nhỏ, có ranh giới và có thể hoàn tất trong thời hạn đã chọn.
- [ ] Hành vi có thể quan sát và có người hiểu nghiệp vụ tham gia.
- [ ] Có người hướng dẫn sẵn sàng pairing và phản hồi tại chỗ.
- [ ] Thành viên biết nhịp Red–Green–Refactor và có ví dụ mẫu.
- [ ] Unit test chạy nhanh, ổn định và có thể chạy riêng.
- [ ] Mục tiêu pilot tập trung vào kỹ năng, chất lượng ví dụ và feedback, không chỉ coverage.
- [ ] Vai trò driver/navigator được luân phiên để mọi người thực hành.
- [ ] Code review đặt câu hỏi về hành vi, dữ liệu và assertion.
- [ ] Nhóm ghi nhận trở ngại kỹ thuật và phản hồi của người tham gia.
- [ ] Có retrospective và một số hành động cải thiện cụ thể.
- [ ] Quyết định mở rộng dựa trên bằng chứng và năng lực hỗ trợ hiện có.

## Kết luận

Đưa TDD vào nhóm hiệu quả nhất khi bắt đầu bằng một phạm vi nhỏ, chọn hành vi có thể kiểm thử nhanh và có người hướng dẫn đồng hành trong công việc thật. Pairing, dojo, review tập trung vào hành vi và retrospective giúp kỹ năng chuyển từ lý thuyết thành thói quen. Đánh giá pilot bằng chất lượng ví dụ, khả năng phát hiện sai lệch, tốc độ feedback và phản hồi của thành viên; không dùng một chỉ số đơn lẻ làm thước đo thành công. Khi nhóm đã hiểu lợi ích, nhận diện trở ngại và có cách hỗ trợ người mới, hãy mở rộng từng bước để TDD trở thành một năng lực cộng tác bền vững.
