# Đo tốc độ, tính ổn định và chi phí bảo trì của bộ kiểm thử

Một bộ kiểm thử tốt cần giúp nhóm nhận ra thay đổi sai càng sớm càng tốt, đưa ra kết quả đáng tin cậy và không tốn quá nhiều công sức để giữ nó hoạt động. Khi dự án lớn dần, số lượng test tăng lên nhưng chất lượng phản hồi có thể giảm: CI chạy lâu hơn, một số test lúc xanh lúc đỏ, lỗi khó xác định nguyên nhân và mỗi lần thay đổi mã lại kéo theo nhiều sửa chữa test không cần thiết.

Trong Test-Driven Development (TDD), bộ kiểm thử là công cụ phản hồi chính của vòng Red–Green–Refactor. Vì vậy, nhóm cần đánh giá ba khía cạnh cùng lúc:

- **Tốc độ:** mất bao lâu để nhận được phản hồi có ích sau một thay đổi?
- **Tính ổn định:** cùng mã và cùng điều kiện có cho kết quả nhất quán không?
- **Chi phí bảo trì:** cần bao nhiêu thời gian và công sức để hiểu, sửa và mở rộng bộ kiểm thử?

Không nên dùng một con số duy nhất để kết luận suite khỏe hay yếu. Một suite có thể rất nhanh nhưng bỏ sót lỗi; suite có coverage cao nhưng nhiều test flaky; hoặc suite ổn định nhưng quá khó sửa khi thiết kế thay đổi. Bài này trình bày cách chọn chỉ số, thu thập dữ liệu, phân tích nguyên nhân và cải thiện suite theo từng bước.

## 1. Bộ kiểm thử tạo ra giá trị gì?

Một test có giá trị khi nó giúp nhóm đưa ra quyết định tốt hơn. Nó có thể:

- Phát hiện hành vi sai trước khi thay đổi được tích hợp.
- Bảo vệ một quy tắc nghiệp vụ hoặc hợp đồng kỹ thuật.
- Chỉ ra vị trí và điều kiện gây lỗi đủ nhanh để người phát triển xử lý.
- Cho phép refactor mà không phải kiểm tra thủ công mọi luồng.
- Ghi lại một lỗi đã từng xảy ra để ngăn nó quay lại.
- Cung cấp phản hồi ổn định trong local development và CI.

Một suite lớn chưa chắc có giá trị lớn. Nhiều test có thể lặp lại cùng một assertion, kiểm tra chi tiết triển khai hoặc phụ thuộc vào dữ liệu dùng chung. Ngược lại, một suite nhỏ nhưng kiểm tra đúng invariant, ranh giới tích hợp và luồng rủi ro cao có thể mang lại phản hồi tốt.

Khi đánh giá, hãy nhìn vào câu hỏi thực tế: test có giúp phát hiện và chẩn đoán lỗi trong thời gian hợp lý không? Mỗi chỉ số cần liên hệ với quyết định cụ thể như tối ưu test chậm, cô lập flaky test, bổ sung kiểm tra ở ranh giới hoặc đơn giản hóa fixture.

## 2. Ba chiều đánh giá chính

| Chiều | Câu hỏi | Dấu hiệu tốt | Dấu hiệu cần điều tra |
|---|---|---|---|
| Tốc độ | Khi thay đổi mã, bao lâu có phản hồi? | Test liên quan chạy nhanh; CI hoàn tất trong thời gian dự đoán được | Thời gian tăng đều; một số test kéo dài; hàng đợi CI lâu |
| Ổn định | Kết quả có lặp lại được không? | Cùng commit cho cùng kết quả | Test lúc xanh lúc đỏ; cần retry; phụ thuộc thứ tự |
| Bảo trì | Test có dễ hiểu và sửa không? | Tên rõ, setup gọn, lỗi dễ chẩn đoán | Fixture phức tạp; nhiều test vỡ khi refactor; helper khó hiểu |

Ba chiều ảnh hưởng lẫn nhau. Một test chậm có thể khiến nhóm ít chạy test hơn, làm phản hồi muộn. Một test flaky có thể khiến nhóm mất niềm tin và bỏ qua cảnh báo. Một test khó bảo trì có thể bị xóa hoặc nới lỏng khi gây cản trở. Vì vậy, tối ưu tốc độ mà không giữ độ tin cậy có thể làm giảm giá trị tổng thể.

## 3. Đo tốc độ: không chỉ nhìn tổng thời gian CI

Có nhiều cách đo tốc độ, mỗi cách phản ánh một phần khác nhau.

### Thời gian chạy thực tế của suite

**Suite wall-clock time** là thời gian từ lúc bắt đầu đến khi toàn bộ nhóm test kết thúc. Đây là thời gian người phát triển và pipeline phải chờ.

**Tổng thời gian thực thi test** là tổng duration của từng test. Khi chạy song song, tổng này có thể lớn hơn wall-clock time. Hai số không thể thay thế cho nhau.

Ví dụ:

| Chỉ số | Giá trị |
|---|---:|
| Wall-clock time | 6 phút 20 giây |
| Tổng thời gian test cộng lại | 18 phút |
| Số worker song song | 4 |
| Test chậm nhất | 42 giây |
| p50 duration | 35 mili giây |
| p95 duration | 1,8 giây |

Suite trên sử dụng song song nên tổng duration lớn hơn thời gian chờ thực tế. Nếu CI chỉ báo một con số, nhóm có thể không thấy một test đơn lẻ quá chậm hoặc chi phí tài nguyên đang tăng.

### Phân vị thời gian p50 và p95

- **p50** là trung vị: một nửa số lần chạy có duration thấp hơn hoặc bằng giá trị này.
- **p95** là phân vị 95: 95% lần chạy có duration thấp hơn hoặc bằng giá trị này.

p50 mô tả trải nghiệm phổ biến. p95 giúp nhìn thấy đuôi chậm và biến động. Nếu p50 ổn định nhưng p95 tăng mạnh, có thể có test thỉnh thoảng chờ mạng, lock, thread hoặc tài nguyên dùng chung.

Đừng chỉ nhìn average. Một số test rất chậm có thể bị che khuất bởi hàng nghìn test nhanh. Theo dõi phân vị và danh sách test chậm nhất để biết cần điều tra ở đâu.

### Thời gian nhận phản hồi đầu tiên

Với người viết mã, điều quan trọng thường là thời gian từ lúc lưu thay đổi hoặc gửi commit đến lúc có kết quả liên quan đầu tiên. Có thể đo:

- Thời gian chạy test unit mục tiêu.
- Thời gian chạy test của module bị ảnh hưởng.
- Thời gian chờ CI khởi động worker.
- Thời gian đến kết quả đầu tiên trong pull request.
- Thời gian đến kết quả đầy đủ của pipeline.

Một suite mất 12 phút nhưng có unit feedback sau 8 giây có thể hỗ trợ TDD tốt hơn suite mất 5 phút nhưng chỉ báo lỗi khi chạy xong tất cả integration test.

### Phân loại thời gian theo tầng

Nên tách thời gian theo loại test:

| Tầng | Ví dụ | Mục đích |
|---|---|---|
| Unit | Domain object, thuật toán, validator | Phản hồi nhanh trong vòng Red–Green |
| Component | Một service cùng adapter giả hoặc thành phần nội bộ | Kiểm tra phối hợp trong một phần hệ thống |
| Integration | Database, broker, HTTP adapter thật | Xác minh ranh giới hạ tầng |
| Contract | Schema và giao thức giữa service | Phát hiện không tương thích |
| End-to-end | Luồng người dùng xuyên hệ thống | Bảo vệ hành trình quan trọng |

Không có tỷ lệ cố định phù hợp cho mọi dự án. Hãy theo dõi suite nào chiếm thời gian, test nào tạo phản hồi có ích và rủi ro nào cần được bảo vệ ở tầng rộng.

## 4. Đo tốc độ ở cấp test và tìm điểm nghẽn

Một báo cáo hữu ích nên cho biết:

- Tên test hoặc test class.
- Tầng test và module.
- Duration.
- Kết quả.
- Số lần retry nếu có.
- Worker hoặc môi trường chạy.
- Thời điểm bắt đầu/kết thúc.
- Nhóm tài nguyên được sử dụng nếu có.

Có thể sắp xếp theo duration giảm dần để tìm test chậm nhất. Nhưng đừng xóa test chỉ vì nó chậm. Hãy xác định test có thực sự cần truy cập mạng, khởi động application context hoặc tạo dữ liệu lớn không.

Một số nguyên nhân thường gặp:

- Test khởi tạo toàn bộ Spring context dù chỉ cần một class.
- Nhiều test lặp lại cùng thao tác seed database.
- Test gọi API ngoài hoặc chờ dịch vụ không ổn định.
- Mỗi test tạo container mới trong khi có thể dùng container dùng chung an toàn.
- Truy vấn N+1 hoặc fixture quá lớn.
- Test chờ bằng sleep thay vì đồng bộ theo sự kiện.
- Chạy song song gây tranh chấp lock, CPU hoặc connection pool.
- Build pipeline tải dependency hoặc compile lặp lại không cần thiết.

Hướng tối ưu nên bắt đầu từ nguyên nhân đo được. Cache dependency, tái sử dụng container hoặc chạy song song có thể hữu ích, nhưng cũng có thể làm tăng trạng thái dùng chung và khiến test kém ổn định nếu không cô lập đúng.

## 5. Phân biệt thời gian test với thời gian pipeline

CI wall-clock time bao gồm nhiều phần ngoài thời gian test:

- Checkout mã nguồn.
- Cài đặt hoặc tải dependency.
- Compile.
- Chuẩn bị database, broker và container.
- Chờ runner hoặc worker.
- Chạy test.
- Thu thập báo cáo và artifact.
- Các bước lint, package hoặc security scan.

Nếu pipeline chậm, cần biết phần nào đang chiếm thời gian. Tối ưu test code không giúp nhiều nếu phần lớn thời gian nằm ở hàng đợi runner hoặc tải dependency.

Nên ghi riêng:

1. Queue time: thời gian chờ worker.
2. Setup time: chuẩn bị môi trường.
3. Build time: compile và đóng gói.
4. Test time: thực thi test.
5. Reporting time: tổng hợp báo cáo.

Khi so sánh theo tuần hoặc theo commit, dùng cùng loại runner hoặc ghi nhận cấu hình CPU, RAM, số worker. Thay đổi phần cứng có thể làm thời gian thay đổi dù suite không đổi.

## 6. Đo tính ổn định: pass một lần chưa đủ

Một test ổn định cho cùng kết quả khi chạy lại trong cùng điều kiện. **Flaky test** là test có thể lúc đạt, lúc thất bại mà không có thay đổi liên quan trong mã hoặc đầu vào.

Flaky test thường xuất hiện do:

- Phụ thuộc thứ tự chạy.
- Dữ liệu hoặc fixture dùng chung.
- Thread race hoặc thiếu đồng bộ.
- Timeout và sleep không phù hợp.
- Đồng hồ, timezone hoặc random không được kiểm soát.
- Mạng hoặc dịch vụ ngoài không ổn định.
- Port, file, queue hoặc database dùng chung.
- Cleanup không hoàn tất sau test thất bại.

Một suite có tỷ lệ pass cuối cùng cao nhờ retry vẫn có thể không ổn định. Hãy đo kết quả lần chạy đầu tiên và số lần phải retry riêng.

## 7. Các chỉ số ổn định nên theo dõi

### First-attempt pass rate

Tỷ lệ test pass ngay lần chạy đầu:

\[
\text{First-attempt pass rate}
=
\frac{\text{Số lần chạy test pass ngay lần đầu}}
{\text{Tổng số lần chạy test}}
\times 100\%
\]

Nếu pipeline tự retry, hãy lấy kết quả lần đầu trước khi retry. Không dùng kết quả cuối sau retry để thay thế.

### Flaky test rate

Có thể đo theo số test ID có kết quả không nhất quán trong một cửa sổ thời gian:

\[
\text{Flaky test rate}
=
\frac{\text{Số test ID có ít nhất một kết quả không nhất quán}}
{\text{Tổng test ID đã chạy}}
\times 100\%
\]

Cần định nghĩa rõ “không nhất quán”: cùng commit, cùng cấu hình và cùng dữ liệu nhưng có cả pass lẫn fail. Nếu môi trường thay đổi hoặc test thất bại do runner bị mất, hãy phân loại riêng thay vì tự động coi đó là flaky logic.

Có thể theo dõi thêm số lần retry:

\[
\text{Retry rate}
=
\frac{\text{Số test execution phải chạy lại}}
{\text{Tổng test execution}}
\times 100\%
\]

Hai chỉ số trả lời hai câu hỏi khác nhau. Một test flaky có thể được retry nhiều lần; nhiều test khác nhau cũng có thể mỗi test chỉ cần retry một lần.

### Failure classification

Không phải mọi failure đều là lỗi sản phẩm hoặc flaky test. Nên phân loại:

| Loại failure | Dấu hiệu | Hành động |
|---|---|---|
| Product regression | Assertion phản ánh hành vi sai ổn định | Điều tra và sửa mã |
| Test defect | Expected, fixture hoặc assertion sai | Sửa test và xác minh hợp đồng |
| Flaky test | Cùng commit cho kết quả không nhất quán | Tìm race, thời gian hoặc trạng thái dùng chung |
| Infrastructure failure | Runner, container, mạng hoặc dịch vụ test hỏng | Sửa môi trường, chạy lại có ghi nhận |
| Configuration failure | Sai biến môi trường, secret hoặc profile | Sửa cấu hình và kiểm tra pipeline |
| Timeout/hang | Test hoặc tác vụ không kết thúc đúng hạn | Xác định điểm chờ và nguyên nhân |

Phân loại tốt giúp tránh sửa mã sản phẩm khi vấn đề nằm ở test runner, hoặc bỏ qua regression vì cho rằng đó chỉ là flaky test.

## 8. Tìm flaky test bằng cách chạy lặp có kiểm soát

Khi nghi ngờ một test không ổn định, hãy:

1. Ghi lại commit, cấu hình runner, seed random và dữ liệu đầu vào.
2. Chạy riêng test nhiều lần.
3. Chạy test cùng nhóm hoặc class.
4. Chạy suite với thứ tự ngẫu nhiên nếu framework hỗ trợ.
5. Chạy song song nếu dự án sử dụng parallel execution.
6. So sánh log, thời gian, thread và tài nguyên.
7. Tạo một test nhỏ điều khiển đúng điều kiện gây race nếu có thể.

Không nên chạy lặp vô hạn để chờ lỗi xuất hiện. Chọn số lần thử có mục đích và ghi nhận kết quả. Chạy lặp có thể tăng khả năng phát hiện, nhưng không chứng minh test ổn định tuyệt đối.

Nếu lỗi chỉ xuất hiện trong CI, hãy so sánh phiên bản JDK, timezone, locale, biến môi trường, số CPU, database engine, cấu hình song song và quyền truy cập file. Đừng mặc định máy local là môi trường chuẩn.

## 9. Đo chi phí bảo trì của test suite

Chi phí bảo trì không chỉ là số dòng test. Một suite khó bảo trì thường khiến người phát triển mất thời gian:

- Tìm hiểu setup phức tạp.
- Cập nhật nhiều test khi một hợp đồng thay đổi.
- Điều tra failure không rõ nguyên nhân.
- Sửa fixture hoặc mock bị lỗi thời.
- Dọn dữ liệu dùng chung.
- Duy trì môi trường tích hợp.
- Chờ pipeline và xử lý retry.
- Xác định test nào còn giá trị và test nào trùng lặp.

Có thể theo dõi một số chỉ số:

| Chỉ số | Cách hiểu | Điều cần quan sát |
|---|---|---|
| Thời gian chẩn đoán failure | Từ lúc failure xuất hiện đến khi xác định nguyên nhân | Log và assertion có đủ rõ không? |
| Thời gian sửa test | Công sức để cập nhật test sau thay đổi hợp đồng | Setup có quá mong manh không? |
| Test churn | Tần suất test phải thay đổi cùng một loại thay đổi production | Test có khóa chi tiết triển khai không? |
| Số test flaky đang mở | Test đã biết không ổn định nhưng chưa xử lý | Có owner và hạn xử lý không? |
| Chi phí fixture | Thời gian tạo, seed và cleanup dữ liệu | Có thể tạo fixture nhỏ hoặc riêng không? |
| Test trùng lặp | Nhiều test bảo vệ cùng một hành vi ở cùng tầng | Có thể giảm lặp mà vẫn giữ bảo vệ không? |
| Thời gian pipeline bị mất do retry | Thời gian chạy lại vì failure không ổn định | Nguồn flaky tập trung ở đâu? |

Không nên dùng số dòng test, số lượng assertion hoặc số lượng test như thước đo trực tiếp của chi phí bảo trì. Test dài đôi khi bảo vệ một luồng quan trọng; test ngắn đôi khi khó hiểu vì helper che giấu quá nhiều.

## 10. Nhận diện test dễ vỡ khi refactor

Một test có thể thất bại dù hành vi công khai không đổi. Ví dụ, test xác minh mọi phương thức nội bộ được gọi theo thứ tự cố định. Khi refactor, nhóm đổi cách tổ chức collaborator nhưng kết quả nghiệp vụ vẫn đúng; test cũ đỏ vì nó kiểm tra cấu trúc thay vì hợp đồng.

Dấu hiệu test dễ vỡ:

- Dùng nhiều mock và verify các lời gọi không thuộc hợp đồng.
- Setup dài hơn hành động đang kiểm tra.
- Mỗi thay đổi tên lớp hoặc phương thức làm nhiều test phải sửa.
- Test cần reflection để truy cập field private.
- Fixture có quá nhiều giá trị không liên quan.
- Assertion phụ thuộc message hoặc thứ tự không ổn định.
- Test phụ thuộc vào dữ liệu do test khác tạo.
- Một thay đổi nhỏ ở implementation làm nhiều test không liên quan thất bại.

Cách cải thiện:

- Kiểm tra kết quả và trạng thái quan sát được.
- Mock tại ranh giới bên ngoài hoặc tương tác có ý nghĩa.
- Dùng object thật cho logic thuần và fake cho trạng thái nhỏ.
- Tạo builder/factory có tên nghiệp vụ.
- Đặt mỗi test một mục tiêu rõ.
- Chỉ xác minh thứ tự lời gọi khi thứ tự là một phần của hợp đồng.
- Giữ dữ liệu fixture tối thiểu và riêng cho từng test.

Không phải mọi failure sau refactor đều là test brittle. Nếu hợp đồng đã thay đổi, test cần cập nhật theo yêu cầu mới. Hãy phân biệt test đang bảo vệ đúng hành vi cũ với test đang khóa chi tiết triển khai.

## 11. Đánh giá khả năng phát hiện lỗi: coverage không phải toàn bộ câu trả lời

Line coverage cho biết dòng nào đã được thực thi. Branch coverage cho biết nhánh điều kiện nào đã được đi qua. Chúng giúp tìm vùng mã chưa được test, nhưng không chứng minh assertion có thể phát hiện lỗi.

Ví dụ, test gọi một phương thức và đi qua nhánh tính phí nhưng không kiểm tra kết quả. Coverage tăng nhưng lỗi tính toán vẫn có thể lọt qua.

Có thể kết hợp:

- **Line/branch coverage:** vùng mã đã được thực thi.
- **Mutation testing:** thay đổi nhỏ có chủ đích trong mã để xem test có phát hiện không.
- **Defect escape:** lỗi được phát hiện sau khi merge hoặc phát hành.
- **Contract coverage:** các trường hợp trong hợp đồng có test hay chưa.
- **Risk coverage:** luồng nghiệp vụ quan trọng có được bảo vệ ở tầng phù hợp không.

Mutation score thường được tính:

\[
\text{Mutation score}
=
\frac{\text{Số mutant bị test phát hiện}}
{\text{Tổng mutant có thể đánh giá}}
\times 100\%
\]

Mutant có thể bị loại khỏi mẫu số nếu là equivalent mutant hoặc không thể đánh giá theo công cụ. Cần ghi rõ cách công cụ phân loại mutant. Mutation testing có chi phí chạy đáng kể, nên thường áp dụng chọn lọc cho module có rủi ro cao hoặc logic quan trọng.

Coverage và mutation score không nên trở thành mục tiêu tối ưu bằng mọi giá. Mục tiêu là có test diễn đạt đúng hành vi và phát hiện được thay đổi sai.

## 12. Đo hiệu quả phản hồi theo rủi ro

Một suite tốt không nhất thiết phải test mọi thứ ở cùng mức độ. Hãy lập danh sách rủi ro và xác định test phù hợp:

| Rủi ro | Test nên có | Vì sao |
|---|---|---|
| Tính toán tiền sai | Unit test và property/boundary test | Nhiều giá trị biên, phản hồi nhanh |
| Giao dịch database không nguyên tử | Integration test | Cần database thật |
| Hợp đồng API thay đổi | Contract test | Bảo vệ producer/consumer |
| Luồng thanh toán xuyên hệ thống | Acceptance/E2E chọn lọc | Xác nhận hành trình quan trọng |
| Callback đến sai thứ tự | Unit test điều khiển Future | Tái lập thứ tự cụ thể |
| Phân quyền sai | Unit/component và security integration test | Kiểm tra cả logic và cấu hình |

Đánh giá hiệu quả bằng câu hỏi: khi một lỗi thuộc rủi ro đó xuất hiện, suite có phát hiện ở tầng phù hợp và đủ sớm không? Một module có coverage 95% nhưng không có test cho transaction quan trọng có thể vẫn thiếu bảo vệ.

## 13. Dùng JUnit Tags để phân tầng và chọn nhóm test

JUnit Jupiter cho phép gắn tag cho test class hoặc phương thức. Ví dụ:

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("unit")
class PricingServiceTest {

    @Test
    void calculatesDiscountForEligibleCustomer() {
        // Arrange, Act, Assert
    }
}
~~~

Integration test có thể gắn tag riêng:

~~~java
import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

@Tag("integration")
class CustomerRepositoryIntegrationTest {

    @Test
    void persistsAndReloadsCustomer() {
        // Sử dụng database test
    }
}
~~~

Có thể dùng thêm tag như slow, contract hoặc e2e. Tên tag nên thống nhất trong nhóm và được cấu hình trong build để chạy đúng tập test.

Ví dụ quy ước pipeline:

| Giai đoạn | Tập test | Mục tiêu |
|---|---|---|
| Khi lập trình | Unit test của module | Phản hồi nhanh |
| Pull request | Unit + component + integration liên quan | Kiểm tra thay đổi trước merge |
| Main branch | Suite rộng hơn và contract test | Phát hiện ảnh hưởng liên module |
| Nightly hoặc lịch định kỳ | E2E, stress, mutation chọn lọc | Kiểm tra rủi ro rộng và xu hướng |

Đây là gợi ý tổ chức, không phải yêu cầu cố định. Nếu dự án nhỏ, có thể chạy toàn bộ suite nhanh ngay ở pull request. Nếu dự án lớn, cần chọn lọc nhưng phải tránh bỏ qua test quan trọng.

## 14. Dùng timeout đúng mục đích

JUnit có thể giới hạn thời gian chạy một test:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.Timeout;

import java.util.concurrent.TimeUnit;

class AsyncServiceTest {

    @Test
    @Timeout(value = 2, unit = TimeUnit.SECONDS)
    void completesWithinExpectedBound() {
        // Kiểm tra một tác vụ có giới hạn thời gian theo hợp đồng
    }
}
~~~

Timeout hữu ích để phát hiện test bị treo hoặc vi phạm giới hạn thời gian có ý nghĩa. Tuy nhiên:

- Không dùng timeout làm cơ chế đồng bộ thread.
- Không chọn ngưỡng quá sát khiến test phụ thuộc tải runner.
- Không thay Thread.sleep bằng một timeout lớn rồi coi đó là đồng bộ đúng.
- Khi test timeout, cần biết nó chờ Future, lock, database hay một latch nào.
- Phân biệt SLA nghiệp vụ với giới hạn an toàn để tránh CI treo.

Nếu cần kiểm tra thời gian nghiệp vụ như hạn thanh toán, dùng Clock giả. Nếu cần kiểm tra scheduler, dùng scheduler điều khiển được. Timeout của test runner chỉ là hàng rào bảo vệ.

## 15. Xây dựng dashboard sức khỏe của suite

Một dashboard nhỏ có thể theo dõi theo commit, branch hoặc tuần:

| Nhóm | Chỉ số | Xu hướng cần quan sát |
|---|---|---|
| Tốc độ | CI wall-clock, test duration, p50/p95 | Tăng liên tục hoặc có bước nhảy |
| Tốc độ | Test chậm nhất, thời gian setup | Một test hoặc fixture chiếm tỷ trọng lớn |
| Ổn định | First-attempt pass rate | Giảm dù mã không thay đổi đáng kể |
| Ổn định | Flaky test rate, retry rate | Tăng hoặc tập trung ở một module |
| Ổn định | Failure theo loại | Infrastructure và product regression bị lẫn |
| Bảo trì | Thời gian chẩn đoán và sửa test | Tăng theo thời gian |
| Bảo trì | Test brittle, duplicate, quarantine | Tồn đọng không có owner |
| Hiệu quả | Coverage, mutation score chọn lọc | Vùng rủi ro quan trọng chưa được bảo vệ |

Một ví dụ báo cáo theo tháng:

| Chỉ số | Tháng trước | Tháng này | Nhận xét |
|---|---:|---:|---|
| CI wall-clock p50 | 8,2 phút | 9,6 phút | Chậm hơn 17% |
| CI wall-clock p95 | 11,5 phút | 16,8 phút | Đuôi chậm tăng mạnh |
| First-attempt pass rate | 99,4% | 97,8% | Cần phân tích retry |
| Flaky test rate | 0,6% | 2,1% | Tăng rõ |
| Test chậm nhất | 31 giây | 74 giây | Tìm nguyên nhân test mới |
| Median triage time | 12 phút | 25 phút | Failure khó chẩn đoán hơn |

Các số trên chỉ là dữ liệu minh họa. Đừng đặt ngưỡng phổ quát cho mọi dự án. Hãy thiết lập baseline từ lịch sử của chính suite, xác định ngưỡng cảnh báo và liên kết từng ngưỡng với hành động cụ thể.

## 16. Đặt ngưỡng và quy tắc hành động

Chỉ số chỉ có ích nếu nhóm biết sẽ làm gì khi chúng thay đổi. Ví dụ:

| Tín hiệu | Hành động gợi ý |
|---|---|
| p95 tăng nhiều lần liên tiếp | Tìm test chậm mới hoặc setup bị lặp |
| Một test chiếm phần lớn thời gian | Tách phần unit khỏi integration nếu hợp đồng cho phép |
| First-attempt pass rate giảm | Phân loại failure trước khi tăng retry |
| Một test flaky tái diễn | Tạo ticket có owner và điều kiện tái hiện |
| Test bị quarantine quá lâu | Đặt hạn xử lý và quyết định sửa hoặc loại bỏ có căn cứ |
| Triage time tăng | Cải thiện tên test, assertion, log và fixture |
| Coverage cao nhưng lỗi vẫn lọt | Kiểm tra assertion, boundary và mutation |
| Nhiều test vỡ cùng một refactor | Xem lại mức độ phụ thuộc vào chi tiết triển khai |

Đừng biến các ngưỡng thành KPI cá nhân. Nếu nhóm bị đánh giá theo số test hoặc coverage, họ có thể thêm test yếu để tăng số liệu. Dùng metric để cải thiện hệ thống phản hồi, không để tạo áp lực làm đẹp dashboard.

## 17. Xử lý flaky test mà không che giấu vấn đề

Khi phát hiện flaky test, cần có quy trình:

1. Ghi lại test ID, commit, môi trường, log và kết quả lần đầu.
2. Phân loại failure là product, test defect, infrastructure hay flaky.
3. Tìm nguyên nhân: shared state, race, thời gian, random, network hoặc cleanup.
4. Viết test nhỏ hoặc thêm instrumentation để tái hiện.
5. Sửa nguyên nhân gốc.
6. Chạy lại test riêng, cùng nhóm và suite.
7. Xóa trạng thái quarantine sau khi đã xác minh.
8. Theo dõi xem lỗi có tái xuất hiện không.

Nếu cần quarantine tạm thời để pipeline không bị chặn bởi một test đã biết flaky, hãy:

- Ghi rõ lý do.
- Gán owner.
- Tạo issue theo dõi.
- Đặt ngày hết hạn hoặc mốc review.
- Vẫn chạy test ở một pipeline riêng nếu có thể.
- Không báo suite hoàn toàn xanh nếu test quan trọng đang bị bỏ qua.

Retry có thể giúp thu thập bằng chứng hoặc giảm gián đoạn tạm thời, nhưng không biến test thành ổn định. Báo cáo cần phân biệt “pass sau retry” với “pass lần đầu”.

## 18. Cải thiện chi phí bảo trì qua thiết kế test

Một số thay đổi thường giảm chi phí bảo trì:

**Dùng test data builder có ý nghĩa.** Thay vì tạo object với mười tham số vị trí, dùng builder có giá trị mặc định hợp lý và tên thể hiện điều kiện.

**Giảm fixture dùng chung có thể thay đổi.** Tạo dữ liệu riêng cho mỗi test; chia sẻ factory hoặc dữ liệu bất biến.

**Giữ assertion gần hành vi.** Người đọc cần biết test đang bảo vệ điều gì mà không phải đi qua nhiều lớp helper.

**Đặt tên theo hành vi.** Tên test nên nói điều kiện và kết quả, ví dụ rejectsNegativeQuantityWithoutChangingStock.

**Giảm verify chi tiết triển khai.** Chỉ xác minh tương tác thuộc hợp đồng.

**Tách test theo tầng.** Unit test không cần khởi động hạ tầng; integration test cần hạ tầng thật ở phạm vi cần kiểm tra.

**Dọn test lỗi thời.** Khi hợp đồng thay đổi, xóa assertion đã lỗi thời sau khi xác minh yêu cầu mới; không giữ test chỉ vì nó tồn tại lâu.

**Cải thiện thông báo failure.** Assertion nên hiển thị expected, actual và dữ liệu phân biệt trường hợp.

Không cần refactor toàn bộ suite cùng lúc. Chọn khu vực gây chi phí cao nhất theo dữ liệu: module có nhiều flaky test, test class chậm nhất hoặc nhóm test thường vỡ sau thay đổi.

## 19. Cẩn trọng với việc chạy song song

Parallel execution có thể giảm wall-clock time nhưng làm tăng tranh chấp tài nguyên. Trước khi bật hoặc tăng worker, hãy kiểm tra:

- Test có dùng static mutable state không?
- Database có schema hoặc ID dùng chung không?
- Có file hoặc port cố định không?
- Có mock server dùng chung không?
- Có test phụ thuộc thứ tự không?
- Thread và executor có được đóng đúng cách không?
- Connection pool và CPU có đủ cho số worker không?

Nếu chạy song song làm suite nhanh hơn nhưng first-attempt pass rate giảm, lợi ích có thể không đáng. Hãy phân vùng resource hoặc dùng lock cho test thật sự phải dùng chung tài nguyên. Thread-safe collection không tự bảo đảm kết quả nghiệp vụ có tính xác định.

## 20. Đánh giá suite sau mỗi thay đổi kiến trúc

Một refactor lớn có thể làm thay đổi vị trí test phù hợp. Ví dụ, khi tách monolith thành service:

- Một số test unit có thể giữ nguyên.
- Test truy cập database cần xác minh repository/adapter.
- Contract test cần bảo vệ API giữa service.
- Một số E2E test có thể được thay bằng component và contract test nhanh hơn.
- Fixture dùng chung cần được phân vùng theo service hoặc test run.

Sau thay đổi kiến trúc, hãy đánh giá lại thời gian, độ ổn định và chi phí bảo trì. Không cố giữ nguyên số lượng test ở từng tầng nếu ranh giới hệ thống đã thay đổi. Mục tiêu là bảo vệ rủi ro với phản hồi phù hợp.

## 21. Quy trình đánh giá và cải thiện bộ kiểm thử

Có thể thực hiện theo chu kỳ định kỳ:

1. **Thu thập baseline.** Lấy duration, kết quả lần đầu, retry, test chậm và failure classification.
2. **Chọn vấn đề lớn nhất.** Ví dụ p95 tăng, flaky test tập trung hoặc triage time cao.
3. **Xác định test và nguyên nhân.** Không tối ưu dựa trên số tổng mà chưa biết nguồn.
4. **Đặt mục tiêu có thể quan sát.** Ví dụ giảm thời gian của một nhóm test hoặc loại bỏ một nguồn flaky.
5. **Thay đổi nhỏ.** Tách fixture, tiêm Clock, bỏ network không cần thiết hoặc cải thiện assertion.
6. **Chạy kiểm tra trước và sau.** So sánh cùng loại runner, cấu hình và tập test.
7. **Kiểm tra tác dụng phụ.** Xác nhận test vẫn bảo vệ đúng hợp đồng và không giảm coverage rủi ro.
8. **Ghi lại quyết định.** Nêu metric thay đổi, nguyên nhân và giới hạn.
9. **Theo dõi sau merge.** Đảm bảo cải thiện tồn tại trong các lần chạy tiếp theo.

~~~mermaid
flowchart TD
    A["Thu thập dữ liệu suite"] --> B["Đọc tốc độ, ổn định, bảo trì"]
    B --> C["Chọn vấn đề có tác động lớn"]
    C --> D["Tìm test và nguyên nhân"]
    D --> E["Đặt mục tiêu có thể đo"]
    E --> F["Thay đổi nhỏ có kiểm soát"]
    F --> G["Chạy lại trên cùng cấu hình"]
    G --> H["So sánh metric và chất lượng bảo vệ"]
    H --> I{"Cải thiện có bền vững?"}
    I -- "Có" --> J["Ghi nhận và tiếp tục theo dõi"]
    I -- "Không" --> D
~~~

## 22. Những sai lầm thường gặp khi đo suite

**Chỉ đo tổng thời gian CI.** Không biết thời gian nằm ở queue, setup hay test. Tách các giai đoạn.

**Chỉ nhìn average duration.** Test chậm hiếm gặp bị che khuất. Theo dõi p50, p95 và test chậm nhất.

**Đếm pass sau retry là ổn định.** Kết quả lần đầu đã thất bại. Theo dõi first-attempt pass rate và retry riêng.

**Coi mọi failure là flaky.** Product regression có thể bị bỏ qua. Phân loại failure theo bằng chứng.

**Dùng coverage làm mục tiêu duy nhất.** Test có thể chạy qua dòng mã nhưng không assertion đúng. Kết hợp boundary, mutation và risk coverage.

**Tối ưu bằng cách xóa test chậm.** Có thể bỏ mất bảo vệ tích hợp quan trọng. Xem test chậm có thể tách hoặc tối ưu setup không.

**Chạy song song mà không cô lập resource.** Wall-clock giảm nhưng flaky tăng. Đánh giá tốc độ cùng stability.

**Quarantine không có hạn.** Test bị bỏ quên và rủi ro không còn được kiểm tra. Gán owner và mốc xử lý.

**Dùng metric để xếp hạng cá nhân.** Dễ dẫn đến hành vi làm đẹp số liệu. Dùng metric để cải thiện quy trình và hệ thống.

**Không ghi nhận thay đổi cấu hình.** So sánh runner khác nhau dẫn đến kết luận sai. Chuẩn hóa hoặc ghi cấu hình khi đo.

## 23. Checklist đánh giá sức khỏe test suite

Trước khi kết luận suite đang cải thiện, hãy kiểm tra:

- [ ] Có baseline wall-clock time và tổng test duration.
- [ ] Có p50, p95 và danh sách test chậm nhất.
- [ ] Đã tách queue, setup, build, test và reporting time.
- [ ] Có thời gian phản hồi đầu tiên cho nhóm test liên quan.
- [ ] First-attempt pass rate được theo dõi độc lập với retry.
- [ ] Flaky test rate có định nghĩa và cửa sổ đo rõ.
- [ ] Failure được phân loại thành product, test, flaky, infrastructure hoặc configuration.
- [ ] Flaky test có owner, ticket và hạn xử lý.
- [ ] Test chậm được tối ưu theo nguyên nhân, không xóa chỉ vì duration.
- [ ] Test dễ vỡ được đánh giá theo hợp đồng và chi tiết triển khai.
- [ ] Chi phí triage, fixture và sửa test được quan sát.
- [ ] Coverage được kết hợp với assertion quality, mutation hoặc risk coverage.
- [ ] Test được phân tầng để hỗ trợ phản hồi nhanh.
- [ ] Parallel execution không làm giảm độ ổn định.
- [ ] Dashboard dẫn đến hành động cụ thể và không trở thành KPI làm đẹp.
- [ ] Cải thiện được xác minh qua nhiều lần chạy cùng cấu hình.

Đánh giá bộ kiểm thử không phải là cuộc thi có nhiều test nhất hoặc thời gian CI ngắn nhất. Một suite hữu ích cần đưa phản hồi sớm, lặp lại đáng tin cậy và có chi phí bảo trì hợp lý. Hãy đo tốc độ bằng nhiều góc nhìn, theo dõi kết quả lần đầu để nhận diện flaky test, và đánh giá chi phí qua thời gian chẩn đoán, sửa chữa cùng mức độ dễ hiểu. Dùng các số liệu đó để chọn thay đổi nhỏ có tác động lớn, rồi xác minh rằng suite vẫn bảo vệ đúng hành vi trong vòng Red–Green–Refactor.

