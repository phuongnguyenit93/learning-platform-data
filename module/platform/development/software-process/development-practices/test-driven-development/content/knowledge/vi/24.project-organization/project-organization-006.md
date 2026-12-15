# Xử lý kiểm thử không ổn định có trách nhiệm và theo dõi việc sửa

Một test được chạy với cùng mã nguồn, dữ liệu và điều kiện nhưng lúc thành công, lúc thất bại mà không có thay đổi liên quan được gọi là **flaky test** (kiểm thử không ổn định). Flaky test làm giảm niềm tin vào bộ kiểm thử: lập trình viên không biết lần đỏ tiếp theo báo lỗi thật hay chỉ là nhiễu, còn CI có thể khiến nhóm bỏ qua cảnh báo quan trọng.

Trong Test-Driven Development (TDD), phản hồi nhanh và đáng tin cậy là điều kiện để duy trì nhịp Red–Green–Refactor. Vì vậy, xử lý flaky test là một phần của chất lượng quy trình phát triển. Nhóm cần thu thập bằng chứng, tìm nguyên nhân, tạm cách ly test khi thật sự cần, giao người chịu trách nhiệm và theo dõi đến khi test được khôi phục. Quarantine chỉ là biện pháp giảm ảnh hưởng trong thời gian sửa; nó không biến một test lỗi thành test đã đạt.

## 1. Nhận diện flaky test và phân biệt với lỗi thật

Một lần test thất bại chưa đủ để kết luận test bị flaky. Có thể mã vừa thay đổi và tạo regression thật, fixture sai, môi trường CI gặp sự cố hoặc test có phụ thuộc không được kiểm soát. Flakiness được xác nhận khi cùng một phiên bản mã và điều kiện tương đương cho kết quả không nhất quán.

Các dấu hiệu thường gặp:

- Test đôi lúc timeout dù không có thay đổi mã liên quan.
- Test chỉ thất bại khi chạy song song hoặc khi chạy cả suite.
- Test phụ thuộc thứ tự: chạy riêng thì xanh, chạy sau test khác thì đỏ.
- Test có sử dụng thời gian thực, random, mạng hoặc tài nguyên dùng chung.
- Assertion phụ thuộc vào thứ tự collection không được bảo đảm.
- Test chờ bằng Thread.sleep và đôi lúc chạy trước khi tác vụ nền hoàn tất.
- Test tích hợp thất bại không ổn định do dịch vụ chưa sẵn sàng hoặc giới hạn tài nguyên CI.

Hãy phân biệt ba nhóm:

| Nhóm | Dấu hiệu | Hướng xử lý |
|---|---|---|
| Regression thật | Thất bại lặp lại theo một đầu vào hoặc thay đổi cụ thể | Sửa mã hoặc điều chỉnh test theo hợp đồng đã xác nhận |
| Flaky test | Cùng revision và điều kiện tương đương nhưng kết quả thay đổi | Điều tra nondeterminism và sửa nguyên nhân |
| Lỗi môi trường/hạ tầng | Nhiều test không liên quan cùng thất bại, có lỗi runner, mạng hoặc dịch vụ | Khắc phục môi trường; không gắn nhãn từng test là flaky nếu chưa có bằng chứng |

Không tự động quarantine một test chỉ vì nó đỏ trên CI. Trước hết hãy xác định liệu lỗi có thể tái hiện ổn định và có liên quan đến thay đổi hiện tại hay không.

## 2. Thu thập bằng chứng trước khi quarantine

Khi nghi ngờ flakiness, ghi nhận thông tin đủ để người khác tái hiện và điều tra:

- Tên test đầy đủ, module/package và tag.
- Commit SHA, nhánh, phiên bản JDK, build tool và phiên bản dependency.
- Runner hoặc agent CI, hệ điều hành, cấu hình tài nguyên.
- Lệnh chạy, thời điểm, thời lượng và số lần chạy.
- Kết quả từng lần chạy, stack trace và log liên quan.
- Test chạy riêng hay trong suite, có bật parallel execution không.
- Dữ liệu, cổng mạng, thư mục, queue hoặc tài nguyên dùng chung.
- Những test chạy ngay trước đó nếu nghi ngờ phụ thuộc thứ tự.

Không đưa token, mật khẩu, dữ liệu cá nhân hoặc payload nhạy cảm vào issue, log hay artifact điều tra. Dùng mã fixture tổng hợp và lọc thông tin xác thực trước khi chia sẻ.

### Tái hiện có kiểm soát

Có thể bắt đầu bằng các bước:

1. Chạy riêng test bị nghi ngờ nhiều lần trên cùng revision.
2. Chạy cả lớp test và toàn suite để tìm phụ thuộc thứ tự.
3. Chạy với parallel execution bật và tắt.
4. Chạy trên máy cục bộ và CI để so sánh môi trường.
5. Nếu framework hỗ trợ random test order, chạy nhiều seed và lưu seed của lần thất bại.
6. So sánh thời gian chạy, log và trạng thái tài nguyên giữa lần xanh và lần đỏ.

Ví dụ với Gradle, có thể chọn một test cụ thể:

~~~bash
./gradlew test --tests "com.example.orders.OrderServiceTest.rejectsDuplicateOrder"
~~~

Với Maven Surefire, có thể dùng tùy chọn -Dtest=ClassName#methodName để chạy một test cụ thể. Lệnh chính xác phụ thuộc cấu hình build hiện tại.

Chạy lặp lại có thể giúp phát hiện flakiness, nhưng không phải bằng chứng duy nhất. Một test có thể chỉ lỗi dưới tải cao hoặc khi chạy song song. Hãy giữ lại điều kiện và seed gây lỗi nếu xác định được.

## 3. Tìm nguyên nhân gốc thay vì chỉ chạy lại

Flaky test thường bắt nguồn từ một nguồn nondeterminism. Phân loại nguyên nhân giúp chọn cách sửa đúng.

| Nguyên nhân | Ví dụ | Cách xử lý thường phù hợp |
|---|---|---|
| Thời gian | Dùng now() hoặc giả định tác vụ hoàn thành trong 100 ms | Tiêm Clock, dùng điều kiện chờ có timeout |
| Random | Dữ liệu sinh ngẫu nhiên không lưu seed | Seed xác định và ghi seed khi thất bại |
| Thứ tự | Dựa vào thứ tự của HashMap hoặc kết quả truy vấn không có ORDER BY | Xác định thứ tự trong hợp đồng hoặc so sánh không phụ thuộc thứ tự |
| Trạng thái chia sẻ | Static mutable state, singleton hoặc cache dùng chung | Cô lập fixture và reset trạng thái có kiểm soát |
| Đồng thời | Race condition, thiếu đồng bộ hoặc chờ theo thời gian cố định | Dùng primitive đồng bộ và kiểm tra bất biến |
| Mạng/dịch vụ | Timeout, rate limit, dịch vụ chưa sẵn sàng | Server test riêng, readiness check, timeout và retry có giới hạn |
| Filesystem | Đường dẫn cố định, file còn sót hoặc khác biệt hệ điều hành | Thư mục tạm riêng và cleanup |
| Database | ID dùng chung, transaction ngoài che hành vi hoặc dữ liệu cũ | Database/schema riêng, fixture độc lập và ranh giới transaction rõ |
| Tài nguyên CI | CPU, memory hoặc worker không ổn định | Đo thời gian, giảm cạnh tranh và tránh giả định tốc độ máy |

### Thời gian và tác vụ bất đồng bộ

Đừng giả định một tác vụ nền hoàn tất sau một khoảng ngủ cố định:

~~~java
Thread.sleep(500);
assertTrue(job.isCompleted());
~~~

Trên máy nhanh, 500 ms có thể lãng phí; trên runner bận, nó có thể chưa đủ. Hãy chờ điều kiện với giới hạn thời gian rõ ràng, ví dụ dùng Awaitility:

~~~java
import static org.awaitility.Awaitility.await;
import static java.util.concurrent.TimeUnit.SECONDS;

await().atMost(5, SECONDS).until(job::isCompleted);
~~~

Điều kiện chờ cần có timeout hữu hạn và thông báo thất bại hữu ích. Không tăng timeout vô hạn để che một deadlock hoặc lỗi không bao giờ hoàn thành.

Với logic phụ thuộc ngày giờ, truyền Clock vào thành phần và dùng Clock.fixed(...) trong test. Khi đó, test có thể kiểm tra thời điểm trước, đúng tại và sau mốc mà không phụ thuộc đồng hồ máy.

### Random và dữ liệu sinh tự động

Nếu test cần random, dùng seed có thể tái lập:

~~~java
long seed = 12345L;
Random random = new Random(seed);
~~~

Trong test sinh dữ liệu, ghi seed vào thông báo hoặc log khi thất bại. Nếu dùng thư viện property-based testing, cấu hình để báo và tái sử dụng seed của lần lỗi. Đừng bỏ tính đa dạng dữ liệu hoàn toàn; hãy giữ khả năng tái hiện để debug.

## 4. Sửa test để độc lập và xác định

Nhiều flaky test được khắc phục bằng cách làm rõ quyền sở hữu tài nguyên và điều kiện chạy:

- Mỗi test tự tạo dữ liệu cần thiết, không chờ test khác chạy trước.
- Dùng ID riêng cho mỗi test hoặc mỗi worker.
- Dùng @TempDir thay cho đường dẫn cố định.
- Đóng stream, connection và client bằng lifecycle phù hợp.
- Dọn đúng tài nguyên do test tạo, kể cả khi assertion thất bại.
- Đặt timeout cho thao tác có thể chờ, nhưng không dùng timeout để thay thế đồng bộ đúng.
- Đưa thứ tự vào truy vấn hoặc assertion chỉ khi thứ tự là một phần hợp đồng.
- Tắt chia sẻ trạng thái mutable giữa test nếu không có cơ chế cô lập.

Với test database, ưu tiên schema hoặc database riêng theo worker. Không dùng DELETE FROM hoặc TRUNCATE trên database chia sẻ giữa các pipeline. Với broker, tạo topic/queue hoặc correlation ID riêng và chỉ xác nhận message thuộc test hiện tại.

## 5. Quarantine là gì và khi nào nên dùng?

Quarantine là việc tạm tách một test đã được xác nhận không ổn định khỏi cổng chặn chính, để test đó không liên tục làm cả nhóm mất khả năng tích hợp. Test vẫn phải được nhận diện, báo cáo và theo dõi riêng.

Chỉ cân nhắc quarantine khi:

- Có bằng chứng test không ổn định trên cùng revision hoặc trong điều kiện tái hiện được.
- Đã loại trừ regression thật và sự cố hạ tầng diện rộng.
- Test đang gây nhiễu đáng kể cho pipeline hoặc vòng phản hồi.
- Có issue theo dõi, người chịu trách nhiệm và thời hạn xử lý.
- Có cách chạy test trong một lane riêng hoặc báo cáo riêng để lỗi không biến mất.
- Nhóm hiểu rõ phạm vi rủi ro nghiệp vụ mà test đang bảo vệ.

Không quarantine chỉ để làm build xanh, để tránh sửa lỗi khó hoặc để loại bỏ một test thường xuyên phát hiện regression thật. Nếu test thất bại ổn định sau một thay đổi, đó là tín hiệu cần sửa mã hoặc cập nhật test theo yêu cầu, không phải flaky test.

### Quarantine không có nghĩa là xóa test

Khi cách ly:

- Giữ test trong repository.
- Gắn tag hoặc metadata quarantine có thể tìm kiếm.
- Ghi issue và liên kết trong mã hoặc cấu hình.
- Chạy test trong job riêng, không chặn pipeline chính theo chính sách đã thống nhất.
- Vẫn lưu kết quả pass/fail và tỷ lệ thất bại.
- Đặt ngày xem xét lại và người sở hữu.

Nếu test bị bỏ qua hoàn toàn, nhóm sẽ không biết nó đã ổn định trở lại hay lỗi còn tồn tại. Một test quarantine không được tính là pass.

## 6. Gắn tag quarantine trong JUnit 5

JUnit 5 có @Tag để phân loại test. Nhóm có thể dùng tag như quarantined để loại khỏi fast gate nhưng vẫn chọn chạy trong một job riêng.

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ExternalInventoryIT {
    @Test
    @Tag("integration")
    @Tag("quarantined")
    void handlesProviderRateLimit() {
        // Test vẫn được giữ lại và chạy trong quarantine lane.
        assertTrue(inventoryClient.isAvailable());
    }
}
~~~

Phần thân trên chỉ minh họa vị trí tag; test thực tế phải có assertion mô tả hành vi cụ thể và fixture ổn định. Không dùng một assertion chung chung chỉ để test biên dịch hoặc có thể chạy.

Ví dụ cấu hình Gradle cho nhóm chạy nhanh loại test quarantine:

~~~groovy
tasks.named('test', Test) {
    useJUnitPlatform {
        excludeTags 'integration', 'quarantined'
    }
}

tasks.register('quarantineTest', Test) {
    description = 'Runs tests temporarily quarantined from the main gate'
    group = 'verification'
    testClassesDirs = sourceSets.test.output.classesDirs
    classpath = sourceSets.test.runtimeClasspath
    useJUnitPlatform {
        includeTags 'quarantined'
    }
}
~~~

Trong cấu hình này, test không chạy các test gắn tag integration hoặc quarantined; quarantineTest chọn riêng tag quarantined. Dự án cần thêm task integration tương ứng để test hạ tầng bình thường vẫn được chạy. Nếu test vừa có tag integration vừa có quarantined, hãy bảo đảm cấu hình include/exclude thực sự đưa nó vào đúng lane.

Với Maven, Surefire/Failsafe có thể chọn hoặc loại JUnit tags qua groups và excludedGroups. Cần kiểm tra cấu hình plugin và quy ước tên test hiện tại để test quarantine không vô tình bị bỏ khỏi mọi task.

## 7. Quản lý danh sách quarantine có owner và hạn xử lý

Mỗi test quarantine cần một bản ghi theo dõi tối thiểu:

| Trường | Nội dung cần ghi |
|---|---|
| Test | Tên lớp và phương thức đầy đủ |
| Lý do | Mô tả hiện tượng và nguyên nhân nghi ngờ |
| Bằng chứng | Link CI run, log đã lọc dữ liệu nhạy cảm, seed hoặc môi trường |
| Ảnh hưởng | Pipeline hoặc hành vi nào bị tác động |
| Owner | Cá nhân hoặc nhóm chịu trách nhiệm điều tra |
| Issue | Liên kết ticket sửa nguyên nhân |
| Ngày quarantine | Thời điểm bắt đầu cách ly |
| Hạn xử lý | Ngày cần sửa hoặc xem xét lại |
| Lane chạy riêng | Job hoặc lệnh vẫn thực thi test |
| Điều kiện khôi phục | Bằng chứng cần có để đưa test về gate chính |

Có thể quản lý các trường này trong issue tracker, dashboard flaky test hoặc annotation theo quy ước dự án. Tránh duy trì một danh sách rời rạc không có owner hoặc không được rà soát.

### Đặt thời hạn rõ ràng

Nhóm có thể đặt chính sách như:

- Owner xác nhận ticket trong ngày làm việc tiếp theo.
- Test thuộc luồng rủi ro cao được ưu tiên xử lý trước.
- Mọi quarantine được xem xét trong mỗi sprint hoặc theo chu kỳ cố định.
- Quarantine quá hạn phải được escalated tới maintainer của module hoặc người phụ trách CI.

Đây là ví dụ chính sách; thời hạn cụ thể cần phù hợp với mức rủi ro và năng lực của nhóm. Điều quan trọng là không để quarantine tồn tại vô thời hạn.

## 8. Theo dõi flaky test bằng số liệu

Không chỉ đếm số test đang quarantine. Hãy theo dõi xu hướng để biết vấn đề có giảm hay tăng:

- **Flake rate:** số lần thất bại được phân loại là flaky chia cho tổng số lần chạy trong khoảng thời gian xác định.
- **Retry pass rate:** tỷ lệ lần chạy lại chuyển từ fail sang pass; chỉ dùng như tín hiệu điều tra, không phải tiêu chí pass.
- **Quarantine count:** số test đang bị cách ly.
- **Quarantine age:** thời gian từ ngày cách ly đến hiện tại.
- **Time to repair:** thời gian từ lúc phát hiện đến lúc sửa và khôi phục.
- **Repeat offender:** test hoặc module tái xuất hiện flakiness nhiều lần.
- **CI noise:** số build bị ảnh hưởng bởi lỗi không ổn định.

Ví dụ bảng theo dõi:

| Test | Lần chạy | Flaky failure | Flake rate | Quarantine age | Owner |
|---|---:|---:|---:|---:|---|
| ExternalInventoryIT.rateLimit | 200 | 8 | 4% | 3 ngày | Team Inventory |
| OrderServiceTest.concurrentSubmit | 500 | 5 | 1% | 1 ngày | Team Orders |
| ReportWriterTest.usesTempFile | 300 | 0 | 0% | Đã khôi phục | Team Reporting |

Các số liệu chỉ minh họa cách trình bày, không phải ngưỡng chất lượng chung. Flake rate phụ thuộc cách đếm và số lần chạy; cần định nghĩa thống nhất trước khi so sánh giữa module.

### Không dùng retry pass để che failure

Một số CI hỗ trợ retry test thất bại. Retry có thể thu thập thêm bằng chứng hoặc giảm gián đoạn tạm thời, nhưng lần đầu thất bại vẫn phải được ghi nhận. Nếu lần retry pass, kết quả nên được phân loại là flaky/retried, không được báo cáo như một lần pass sạch.

Không cấu hình retry vô hạn hoặc tự động retry mọi loại lỗi. Với lỗi nghiệp vụ tái hiện ổn định, retry chỉ làm chậm việc phát hiện regression. Với test gọi dịch vụ ngoài, retry cần có giới hạn, backoff và chỉ áp dụng khi thao tác an toàn để gửi lại.

## 9. Thiết kế CI để quarantine vẫn nhìn thấy được

Pipeline cần phân biệt rõ các trạng thái:

| Trạng thái | Ý nghĩa | Ảnh hưởng tới gate |
|---|---|---|
| Passed | Test chạy và assertion đạt | Được tính là pass |
| Failed | Test thất bại ổn định hoặc chưa phân loại | Chặn theo chính sách test chính |
| Flaky/retried | Lần đầu thất bại, lần sau thành công | Vẫn ghi nhận cảnh báo và điều tra |
| Quarantined | Test tạm nằm ngoài gate chính | Không chặn gate chính nhưng vẫn chạy lane riêng |
| Skipped | Test không được thực thi | Không được tính là pass |
| Infrastructure error | Runner hoặc hạ tầng không đáp ứng | Báo riêng để phân biệt với lỗi sản phẩm |

CI nên lưu báo cáo JUnit XML, log đã lọc bí mật và thông tin retry. Dashboard cần hiển thị test quarantine, lần chạy cuối, owner và tuổi ticket. Nếu job quarantine không chạy hoặc bị lỗi môi trường, trạng thái đó cũng cần được hiển thị; không nên coi “không có báo cáo” là test pass.

Một pipeline tham khảo:

~~~text
Pull request
    |
    v
Fast tests (gate chính)
    |
    +----> Failed: chặn theo chính sách
    |
    v
Integration tests (gate chính)
    |
    v
Quarantine lane (không chặn gate, vẫn báo cáo)
    |
    v
Tổng hợp kết quả + cảnh báo owner
    |
    v
Merge decision theo chính sách dự án
~~~

Không phải mọi test quarantine đều có thể cho phép tiếp tục phát hành. Nếu test bảo vệ một rủi ro nghiêm trọng như tính đúng đắn giao dịch hoặc quyền truy cập, nhóm cần một biện pháp kiểm soát thay thế hoặc giữ gate chặn cho đến khi có bằng chứng an toàn. Quyết định phải dựa trên rủi ro, không chỉ dựa trên mức độ phiền toái của test.

## 10. Khi nào nên khôi phục test về gate chính?

Một test chỉ nên được bỏ quarantine khi:

1. Nguyên nhân gốc đã được xác định hoặc có biện pháp kiểm soát rõ ràng.
2. Bản sửa đã được review và có regression test nếu cần.
3. Test chạy lặp lại ổn định trong điều kiện từng gây lỗi.
4. Test chạy độc lập và trong suite.
5. Test chạy với parallel execution nếu suite hỗ trợ chạy song song.
6. CI lane riêng không còn ghi nhận lỗi bất thường trong khoảng quan sát đã thống nhất.
7. Owner cập nhật ticket và bỏ tag quarantine.

Không có một số lần chạy xanh áp dụng cho mọi test. Với test rủi ro thấp, một số lần chạy lặp trong nhiều job có thể đủ để xác nhận sửa lỗi hiển nhiên. Với test concurrency hoặc hạ tầng quan trọng, cần nhiều lần chạy, nhiều seed hoặc tải đại diện hơn. Hãy ghi tiêu chí trước khi đánh giá kết quả để tránh chọn tiêu chí sau khi đã thấy số liệu.

Sau khi khôi phục, tiếp tục theo dõi flake rate. Nếu test lại không ổn định, mở lại ticket hoặc tạo issue mới liên kết với lịch sử trước đó.

## 11. Những cách xử lý không nên dùng

| Cách làm | Vấn đề | Thay thế phù hợp |
|---|---|---|
| Tăng timeout liên tục | Che tác vụ treo hoặc thiếu đồng bộ | Đợi điều kiện có timeout hợp lý và điều tra nguyên nhân |
| Retry cho đến khi xanh | Che failure và làm CI khó tin cậy | Retry có giới hạn, lưu lần fail và gắn nhãn flaky |
| Xóa test gây đỏ | Mất bảo vệ hồi quy | Giữ test, sửa nguyên nhân hoặc quarantine có trách nhiệm |
| Đánh dấu Disabled không có ticket | Không ai biết test bị bỏ qua vì sao | Tag quarantine, owner, issue và lane riêng |
| Quarantine toàn bộ lớp/module | Loại bỏ nhiều bằng chứng hơn mức cần thiết | Cách ly đúng test hoặc nhóm tối thiểu |
| Coi test quarantine là pass | Báo cáo chất lượng sai | Trạng thái riêng và báo cáo rõ |
| Dùng sleep cố định | Phụ thuộc tốc độ runner | Đồng bộ theo điều kiện và timeout |
| Sửa assertion cho dễ xanh | Làm yếu hợp đồng kiểm thử | Giữ oracle và sửa nguyên nhân thật |
| Đổ lỗi cho CI ngay lập tức | Bỏ qua race hoặc trạng thái chia sẻ trong mã | So sánh môi trường và tái hiện có kiểm soát |

## 12. Ví dụ quy trình xử lý một flaky test

Giả sử ExternalInventoryIT.rateLimit đôi khi thất bại với timeout. Test chạy xanh khi thực thi riêng nhưng đôi lúc đỏ khi suite chạy song song.

Một quy trình điều tra:

1. Lưu CI run, commit SHA, log và cấu hình parallel execution.
2. Chạy riêng test nhiều lần; kết quả ổn định.
3. Chạy lớp test với parallel execution; lỗi tái hiện.
4. Kiểm tra fixture và phát hiện nhiều test dùng chung một queue.
5. Xác nhận các message của test khác làm thay đổi kết quả consumer.
6. Sửa fixture để mỗi test dùng queue riêng hoặc correlation ID riêng.
7. Chạy lại test riêng, cả lớp và suite song song.
8. Nếu test từng bị quarantine, giữ nó trong lane riêng trong thời gian quan sát đã định.
9. Khi tiêu chí ổn định đạt, bỏ tag quarantine, cập nhật ticket và theo dõi sau khôi phục.

Trong trường hợp này, nguyên nhân là tài nguyên dùng chung chứ không phải logic xử lý rate limit. Chỉ tăng timeout hoặc retry sẽ không giải quyết xung đột.

Một ví dụ khác: test kiểm tra thời hạn khuyến mãi dùng LocalDate.now() và thất bại gần nửa đêm. Cách sửa là truyền Clock vào logic và dùng Clock.fixed trong test, không quarantine lâu dài một test có thể trở nên xác định bằng thay đổi nhỏ.

## 13. Tích hợp trách nhiệm xử lý flaky test vào quy trình nhóm

Để tránh tình trạng mọi người đều thấy nhưng không ai sửa:

- Người phát hiện tạo issue với bằng chứng và mức độ ảnh hưởng.
- Người sở hữu module xác nhận phân loại regression, flaky hay lỗi môi trường.
- Maintainer quyết định quarantine theo chính sách và mức rủi ro.
- Owner điều tra, sửa nguyên nhân và bổ sung test phòng tái diễn.
- Người review kiểm tra rằng assertion vẫn bảo vệ đúng hành vi.
- Người phụ trách CI cập nhật tag/lane và dashboard nếu cần.
- Nhóm rà soát danh sách quarantine theo chu kỳ và escalated mục quá hạn.

Với test ảnh hưởng tới dữ liệu, thanh toán, bảo mật hoặc tính nhất quán, cần đánh giá rủi ro trước khi bỏ nó khỏi gate chính. Nếu tạm quarantine, phải xác định biện pháp kiểm soát thay thế và người có quyền chấp nhận rủi ro.

## 14. Checklist xử lý và theo dõi flaky test

| Câu hỏi | Dấu hiệu đạt |
|---|---|
| Đã xác minh đây là flaky test chưa? | Cùng revision và điều kiện tương đương có kết quả không nhất quán |
| Đã loại trừ regression thật và lỗi môi trường diện rộng chưa? | Có phân loại dựa trên bằng chứng |
| Có log và điều kiện tái hiện không? | Lưu test name, commit, runner, seed và lệnh chạy |
| Nguyên nhân gốc đã được điều tra chưa? | Xem xét thời gian, random, thứ tự, trạng thái và tài nguyên |
| Có cần quarantine không? | Ảnh hưởng đủ lớn và đã cân nhắc rủi ro |
| Quarantine có đúng phạm vi không? | Chỉ cách ly test tối thiểu cần thiết |
| Có owner, issue và hạn xử lý không? | Người chịu trách nhiệm và ngày xem xét rõ |
| Test vẫn được chạy và báo cáo không? | Có lane riêng, kết quả không bị tính nhầm là pass |
| Retry có giữ lại bằng chứng không? | Lần fail đầu được ghi nhận, retry có giới hạn |
| Tiêu chí khôi phục đã được xác định chưa? | Chạy ổn định riêng, trong suite và song song khi phù hợp |
| Sau khôi phục có theo dõi không? | Flake rate và sự cố tái diễn được giám sát |

## 15. Duy trì phản hồi đáng tin cậy trong TDD

TDD phụ thuộc vào việc test đỏ và xanh có ý nghĩa. Khi flaky test xuất hiện, nhóm cần bảo vệ độ tin cậy của vòng phản hồi bằng cách điều tra nguyên nhân thay vì bình thường hóa các lần thất bại ngẫu nhiên. Quarantine có thể giảm tác động ngắn hạn, nhưng phải đi cùng owner, issue, thời hạn, báo cáo riêng và tiêu chí khôi phục.

Một bộ kiểm thử đáng tin cậy không phải bộ không bao giờ có lỗi môi trường. Đó là bộ mà nhóm phân biệt được lỗi sản phẩm, lỗi hạ tầng và nondeterminism; có bằng chứng để xử lý từng loại; và không để test bị cách ly biến mất khỏi trách nhiệm bảo trì. Khi test được sửa và đưa trở lại gate chính, vòng Red–Green–Refactor lấy lại được phản hồi có thể tin cậy.
