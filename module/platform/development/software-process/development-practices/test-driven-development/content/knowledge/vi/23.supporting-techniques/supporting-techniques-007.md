# Phối hợp TDD với kiểm thử khám phá, hiệu năng và bảo mật theo rủi ro

Trong chương **Kỹ thuật bổ trợ** của module **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT**, Test-Driven Development (TDD) giúp phát triển hành vi theo chu trình Red–Green–Refactor. Kiểm thử trước mô tả một ví dụ hoặc quy tắc cụ thể, mã được bổ sung vừa đủ để đạt Green, sau đó thiết kế được cải thiện khi toàn bộ kiểm thử liên quan vẫn xanh.

Tuy nhiên, TDD không tự khám phá mọi hành vi chưa biết, không đo được khả năng chịu tải của hệ thống và cũng không chứng minh ứng dụng an toàn trước mọi cách sử dụng sai. Để có bằng chứng đầy đủ hơn, nhóm cần phối hợp TDD với ba hoạt động bổ trợ:

- **Kiểm thử khám phá (exploratory testing):** chủ động tìm hành vi bất ngờ, giả định sai, luồng sử dụng khó dự đoán và trường hợp chưa được mô tả.
- **Kiểm thử hiệu năng (performance testing):** đo thời gian phản hồi, thông lượng, mức sử dụng tài nguyên và khả năng duy trì tải.
- **Kiểm thử bảo mật (security testing):** kiểm tra ranh giới tin cậy, quyền truy cập, dữ liệu đầu vào, cấu hình và khả năng chống lạm dụng.

Không phải tính năng nào cũng cần cùng mức kiểm thử. Hãy chọn hoạt động dựa trên rủi ro: mức độ ảnh hưởng nếu lỗi xảy ra, khả năng lỗi xuất hiện, mức độ phơi bày và độ khó phát hiện. TDD cung cấp phản hồi nhanh cho quy tắc xác định; exploratory, performance và security testing tìm những loại rủi ro mà ví dụ đơn lẻ có thể chưa bao phủ.

## Tách mục tiêu của từng hoạt động kiểm thử

Mỗi hoạt động trả lời một nhóm câu hỏi khác nhau:

| Hoạt động | Câu hỏi chính | Bằng chứng thường thu được |
|---|---|---|
| TDD và kiểm thử tự động | Hành vi đã mô tả có đúng với các đầu vào và trạng thái này không? | Assertion lặp lại được ở cấp unit, integration hoặc acceptance |
| Kiểm thử khám phá | Điều gì xảy ra khi người dùng kết hợp thao tác theo cách chưa được dự đoán? | Phát hiện mới, ghi chú phiên kiểm thử, bước tái hiện |
| Kiểm thử hiệu năng | Hệ thống phản hồi và sử dụng tài nguyên ra sao dưới tải đại diện? | Latency percentile, throughput, error rate, CPU, memory, database metrics |
| Kiểm thử bảo mật | Người dùng hoặc thành phần không tin cậy có thể vượt ranh giới hoặc làm lộ dữ liệu không? | Kết quả kiểm tra quyền, cấu hình, phân tích mã, kiểm thử xâm nhập và bằng chứng tái hiện |

Các hoạt động này bổ sung cho nhau. Một unit test có thể xác nhận chính sách phân quyền cho một vai trò cụ thể; exploratory testing có thể phát hiện một chuỗi thao tác khiến giao diện giữ lại dữ liệu của tài khoản trước; kiểm thử bảo mật có thể xác nhận API không cho người dùng khác đọc tài nguyên; kiểm thử hiệu năng có thể phát hiện truy vấn phân quyền làm tăng độ trễ khi dữ liệu lớn.

Không nên xem một loại kiểm thử là thay thế hoàn toàn cho loại khác. Tăng số lượng unit test không tự chứng minh hệ thống đáp ứng SLO dưới tải. Một báo cáo quét bảo mật không chứng minh mọi luồng nghiệp vụ đều được phân quyền đúng.

## Chọn mức kiểm thử theo rủi ro

Trước khi lập kế hoạch, xác định tài sản cần bảo vệ, hành vi quan trọng và hậu quả nếu xảy ra lỗi. Có thể đánh giá rủi ro bằng cách xem xét:

- **Ảnh hưởng:** lỗi có làm mất tiền, lộ dữ liệu, gián đoạn dịch vụ hoặc làm sai kết quả nghiệp vụ không?
- **Khả năng xảy ra:** logic mới, độ phức tạp, thay đổi gần đây hoặc lịch sử sự cố có làm lỗi dễ xuất hiện không?
- **Mức phơi bày:** chức năng có được gọi công khai qua Internet, bởi nhiều vai trò hoặc bởi hệ thống bên ngoài không?
- **Khả năng phát hiện:** lỗi có dễ nhận biết trong unit test hoặc log hay chỉ xuất hiện dưới tải và dữ liệu thực tế?
- **Khả năng phục hồi:** có thể rollback, retry hoặc khôi phục dữ liệu sau lỗi không?

Một cách xếp hạng đơn giản là chấm từng yếu tố theo mức thấp, vừa hoặc cao, sau đó ưu tiên rủi ro có ảnh hưởng lớn và khó phát hiện. Không cần biến điểm số thành công thức chính xác giả tạo; mục đích là giúp nhóm giải thích vì sao một luồng cần thêm kiểm thử.

| Rủi ro | Ví dụ | Hoạt động nên ưu tiên |
|---|---|---|
| Quy tắc nghiệp vụ rõ và có nhiều trường hợp biên | Tính giảm giá, chuyển trạng thái đơn | TDD, unit test, property-based test |
| Hành vi người dùng khó dự đoán | Giỏ hàng qua nhiều tab, thao tác lặp, quay lại trang | Exploratory testing và regression test |
| Tải lớn hoặc dữ liệu tăng nhanh | Tìm kiếm, báo cáo, API danh sách | Performance testing, profiling và kiểm thử truy vấn |
| Dữ liệu nhạy cảm hoặc quyền truy cập phức tạp | Hồ sơ cá nhân, hóa đơn, thông tin thanh toán | Security testing, kiểm thử phân quyền và audit |
| Phụ thuộc dịch vụ ngoài | Payment gateway, email, identity provider | Contract/integration test, sandbox và kiểm tra timeout |
| Thay đổi ảnh hưởng nhiều tầng | Luồng checkout từ API đến database và broker | Unit/integration test cùng một số E2E trọng yếu |

Một tính năng có thể mang nhiều loại rủi ro. Ví dụ thanh toán cần TDD cho quy tắc tính tiền, exploratory testing cho luồng giỏ hàng, performance testing cho thời gian checkout giờ cao điểm và security testing cho quyền xem giao dịch.

## Bắt đầu từ TDD cho hành vi xác định

Khi yêu cầu đã rõ, viết kiểm thử tự động trước cho quy tắc có thể diễn đạt bằng đầu vào và kết quả. Ví dụ, hệ thống chỉ cho phép chủ đơn hàng hoặc nhân viên hỗ trợ có quyền phù hợp đọc đơn hàng.

Một chính sách phân quyền nhỏ:

~~~java
import java.util.Set;

record Actor(String id, Set<String> roles) {}
record Order(String ownerId) {}

final class OrderAccessPolicy {
    boolean canRead(Actor actor, Order order) {
        if (actor == null || order == null) {
            return false;
        }

        return actor.id().equals(order.ownerId())
            || actor.roles().contains("SUPPORT");
    }
}
~~~

Các ví dụ JUnit 5:

~~~java
import java.util.Set;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class OrderAccessPolicyTest {
    private final OrderAccessPolicy policy = new OrderAccessPolicy();
    private final Order order = new Order("customer-10");

    @Test
    void allowsOwnerToReadOrder() {
        Actor owner = new Actor("customer-10", Set.of());

        assertTrue(policy.canRead(owner, order));
    }

    @Test
    void deniesDifferentCustomer() {
        Actor anotherCustomer = new Actor("customer-20", Set.of());

        assertFalse(policy.canRead(anotherCustomer, order));
    }

    @Test
    void allowsSupportRole() {
        Actor support = new Actor("agent-3", Set.of("SUPPORT"));

        assertTrue(policy.canRead(support, order));
    }

    @Test
    void deniesMissingActor() {
        assertFalse(policy.canRead(null, order));
    }
}
~~~

Các test xác nhận một phần hợp đồng phân quyền. Trong hệ thống thật, cần kiểm tra thêm việc Actor được xác thực từ danh tính đáng tin cậy, vai trò được cấp đúng, API không cho phép caller tự gửi ownerId để giả danh và mọi endpoint đọc tài nguyên đều thực thi chính sách. Một policy unit test không chứng minh toàn bộ đường đi HTTP đã áp dụng policy.

Đây là nơi TDD hữu ích: mỗi yêu cầu phân quyền mới có thể được mô tả bằng một test nhỏ, chạy Red, triển khai điều kiện tối thiểu để Green, rồi refactor. Sau đó kiểm thử tích hợp xác nhận middleware, controller và repository cùng thực thi hợp đồng đó.

## Dùng kiểm thử khám phá để tìm điều chưa được mô tả

Kiểm thử khám phá không chỉ là nhấn ngẫu nhiên vào giao diện. Người kiểm thử học hệ thống trong lúc thiết kế và thực hiện các thử nghiệm có mục tiêu. Họ quan sát kết quả, điều chỉnh giả thuyết và tìm các tình huống mà kịch bản định trước chưa bao phủ.

Một phiên exploratory testing nên có:

- **Mục tiêu hoặc charter:** câu hỏi cần khám phá, ví dụ “Tìm cách giỏ hàng có thể hiển thị sai dữ liệu khi người dùng đổi tài khoản”.
- **Phạm vi:** chức năng, vai trò, môi trường và loại dữ liệu được phép dùng.
- **Thời lượng:** khoảng thời gian tập trung, thường gọi là timebox.
- **Dữ liệu và điều kiện:** tài khoản thử nghiệm, trạng thái ban đầu và phụ thuộc.
- **Oracle:** cách nhận biết kết quả đúng, gồm quy tắc sản phẩm, invariant, log hoặc trạng thái quan sát được.
- **Ghi nhận:** bước thao tác, dữ liệu, kết quả, ảnh chụp hoặc request ID cần thiết để tái hiện.
- **Kết quả:** phát hiện, câu hỏi chưa rõ và test tự động cần bổ sung.

Ví dụ charter:

~~~text
Mục tiêu:
Tìm lỗi rò rỉ dữ liệu giữa hai tài khoản khi thay đổi phiên đăng nhập.

Phạm vi:
Giỏ hàng, trang chi tiết đơn hàng và lịch sử mua hàng.

Thử nghiệm:
- Đăng nhập tài khoản A và thêm sản phẩm vào giỏ.
- Mở thêm tab, đăng xuất rồi đăng nhập tài khoản B.
- Quay lại tab cũ và làm mới trang.
- Dùng nút Back/Forward và mở trực tiếp URL đơn hàng của A.
- Lặp lại sau khi phiên hết hạn.

Oracle:
B chỉ nhìn thấy dữ liệu thuộc B; API phải từ chối truy cập tài nguyên của A.

Ghi nhận:
Tài khoản, bước thao tác, URL, response, thời điểm và correlation ID.
~~~

Charter định hướng việc khám phá nhưng không buộc người kiểm thử đi theo một kịch bản cứng. Khi phát hiện điều bất thường, họ có thể mở rộng thử nghiệm để tìm điều kiện gây lỗi.

## Chuyển phát hiện khám phá thành kiểm thử có thể lặp lại

Một phát hiện chỉ hữu ích lâu dài khi nhóm có thể hiểu và tái hiện nó. Khi exploratory testing tìm thấy lỗi:

1. Ghi lại trạng thái ban đầu, vai trò, dữ liệu và các bước cụ thể.
2. Xác nhận kết quả quan sát được và kết quả đúng theo yêu cầu.
3. Thu hẹp số bước đến chuỗi ngắn nhất có thể tái hiện.
4. Xác định tầng phù hợp để bảo vệ hành vi: unit, integration, API hoặc E2E.
5. Viết regression test trước khi sửa nếu có thể tái hiện ổn định.
6. Chạy test để thấy Red, sửa lỗi để đạt Green rồi refactor.
7. Giữ lại charter hoặc ghi chú khám phá nếu còn những nhánh chưa được tự động hóa.

Ví dụ, phiên khám phá phát hiện tab cũ vẫn hiển thị giỏ hàng của tài khoản A sau khi đăng nhập B. Có thể chuyển phát hiện thành:

- Unit test xác nhận cart service luôn nhận customer ID từ principal đã xác thực.
- Integration test xác nhận API không trả giỏ hàng của tài khoản khác.
- E2E test xác nhận luồng đổi tài khoản không để lộ dữ liệu giữa hai phiên.

Không nhất thiết biến mọi thao tác khám phá thành E2E. Hãy đặt regression test ở tầng thấp nhất có thể tái hiện lỗi và giữ một số E2E cho hành trình xuyên hệ thống có giá trị cao.

## Phối hợp exploratory testing với TDD trong cùng một tính năng

Một chu trình thực tế có thể diễn ra như sau:

1. PO, developer và tester làm rõ hành vi đã biết.
2. Developer viết test cho quy tắc xác định theo TDD.
3. Tester khám phá các luồng, vai trò và tổ hợp dữ liệu chưa được mô tả.
4. Nhóm phân loại phát hiện: lỗi sản phẩm, yêu cầu chưa rõ, vấn đề usability hay giới hạn môi trường.
5. Với lỗi có thể tái hiện, bổ sung regression test ở tầng phù hợp.
6. Developer sửa theo Red–Green–Refactor.
7. Tester khám phá lại vùng vừa sửa và các luồng lân cận để tìm hồi quy mới.

TDD và exploratory testing có thể diễn ra song song. Developer không cần đợi toàn bộ phiên khám phá kết thúc mới viết test; tester cũng không cần đợi mọi unit test hoàn tất mới thử các giả định về trải nghiệm và phối hợp.

## Kiểm thử hiệu năng bắt đầu từ mục tiêu đo lường

Performance testing cần có câu hỏi đo lường rõ ràng. “Hệ thống phải nhanh” không đủ để đánh giá. Hãy xác định các chỉ số có ý nghĩa:

- **Latency:** thời gian phản hồi; nên xem percentile như p50, p95 và p99 thay vì chỉ trung bình.
- **Throughput:** số yêu cầu hoặc giao dịch xử lý trong một đơn vị thời gian.
- **Error rate:** tỷ lệ lỗi hoặc timeout dưới tải.
- **Resource utilization:** CPU, memory, network, disk và connection pool.
- **Saturation:** thời điểm tài nguyên đạt giới hạn khiến latency hoặc error tăng nhanh.
- **Queue lag:** độ trễ xử lý trong hàng đợi hoặc pipeline bất đồng bộ.

Mục tiêu cần dựa trên SLO, yêu cầu sản phẩm, hành vi người dùng và năng lực hạ tầng. Các con số minh họa trong test phải được xem xét theo môi trường; không lấy một ngưỡng tùy ý làm cam kết production.

Ví dụ, một API tìm kiếm có thể cần đáp ứng p95 trong một giới hạn đã được nhóm thống nhất ở mức tải dự kiến, với tỷ lệ lỗi dưới ngưỡng chấp nhận. Bài kiểm thử phải ghi rõ dữ liệu, số người dùng đồng thời, tốc độ gửi yêu cầu, thời gian warm-up và môi trường chạy.

## Chọn loại kiểm thử hiệu năng theo câu hỏi

| Loại kiểm thử | Mục đích | Ví dụ sử dụng |
|---|---|---|
| Load test | Đo hệ thống ở tải dự kiến | Lưu lượng thông thường trong giờ làm việc |
| Stress test | Tìm giới hạn và cách hệ thống suy giảm | Tăng tải vượt mức dự kiến có kiểm soát |
| Spike test | Quan sát phản ứng trước biến động tải đột ngột | Lượng truy cập tăng nhanh sau chiến dịch |
| Soak/endurance test | Phát hiện suy giảm theo thời gian | Memory leak, connection leak, queue tích tụ |
| Scalability test | Đánh giá khả năng mở rộng khi thêm tài nguyên | Tăng số instance và quan sát throughput |
| Benchmark | So sánh một thành phần hoặc phiên bản trong điều kiện cố định | So sánh thuật toán hoặc truy vấn trước/sau tối ưu |

Không chạy mọi loại kiểm thử cho mọi thay đổi. Thay đổi thuật toán tìm kiếm có thể cần benchmark; thay đổi connection pool cần load hoặc soak test; thay đổi giao diện ít ảnh hưởng backend có thể không cần performance suite riêng.

## Ví dụ kịch bản tải API

Một kịch bản k6 có thể gửi yêu cầu đến endpoint tìm kiếm và kiểm tra response cùng các ngưỡng đã thống nhất:

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  stages: [
    { duration: '1m', target: 10 },
    { duration: '3m', target: 30 },
    { duration: '1m', target: 0 }
  ],
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<500']
  }
};

export default function () {
  const baseUrl = __ENV.BASE_URL;
  const response = http.get(
    baseUrl + '/api/products?query=notebook'
  );

  check(response, {
    'search returns success': (res) => res.status === 200
  });
}
~~~

Trong ví dụ, ngưỡng p95 dưới 500 ms và tỷ lệ lỗi dưới 1% chỉ là giá trị minh họa cho cách khai báo. Trước khi dùng, thay bằng SLO phù hợp, xác nhận dữ liệu và hạ tầng thử nghiệm, rồi lưu baseline để so sánh.

Một kết quả load test cần ghi lại phiên bản ứng dụng, cấu hình máy, database, dữ liệu, số virtual users, stages, thời gian warm-up và các chỉ số tài nguyên. Nếu thiếu bối cảnh, hai lần chạy khó so sánh và một cải thiện có thể chỉ đến từ môi trường khác.

## Dùng TDD cho những quyết định hiệu năng có thể xác định

TDD có thể bảo vệ các quy tắc ảnh hưởng đến hiệu năng mà không biến unit test thành bài đo tải:

- Truy vấn phân trang không được trả quá page size.
- Bộ lọc phải áp dụng trước khi chuyển đổi toàn bộ dữ liệu.
- Cache key phải phân biệt tenant hoặc người dùng khi dữ liệu riêng tư.
- Thuật toán phải giữ giới hạn số phần tử hoặc số lần gọi dịch vụ theo hợp đồng.
- Batch processor phải xử lý đúng kích thước lô đã cấu hình.
- Một request không được gọi cùng dependency lặp lại ngoài yêu cầu.

Ví dụ, một unit test có thể xác nhận service yêu cầu repository lấy đúng trang và kích thước trang. Nó không chứng minh truy vấn SQL có kế hoạch thực thi tốt dưới hàng triệu bản ghi. Điều đó cần integration test và profiling với database đại diện.

Tránh assertion kiểu “method phải chạy dưới 10 ms” trong unit test thông thường. Thời gian phụ thuộc CPU, JIT, tải máy và môi trường CI. Dùng benchmark chuyên dụng hoặc performance test ở môi trường được kiểm soát để đo tốc độ.

## Kiểm thử bảo mật theo ranh giới tin cậy

Security testing bắt đầu bằng việc hiểu tài sản, tác nhân, ranh giới và luồng dữ liệu:

- **Tài sản:** thông tin cá nhân, token, thông tin thanh toán, dữ liệu khách hàng, bí mật hệ thống.
- **Tác nhân:** người dùng đã xác thực, người dùng chưa xác thực, nhân viên, dịch vụ nội bộ và bên thứ ba.
- **Entry point:** API, giao diện, upload, webhook, message consumer, batch import.
- **Trust boundary:** nơi dữ liệu hoặc danh tính đi từ vùng ít tin cậy sang vùng cần bảo vệ.
- **Abuse case:** cách sử dụng sai hoặc cố ý vượt giới hạn có thể gây hại.

Có thể dùng threat modeling để liệt kê giả định và rủi ro trước khi viết test. Ví dụ STRIDE giúp nhóm suy nghĩ về giả mạo danh tính, sửa đổi dữ liệu, chối bỏ hành động, lộ thông tin, từ chối dịch vụ và nâng quyền. Đây là khung gợi ý để đặt câu hỏi, không phải danh sách có thể thay thế phân tích hệ thống.

## Đưa yêu cầu bảo mật vào TDD

Nhiều yêu cầu bảo mật có thể diễn đạt thành hành vi xác định:

- Người dùng không có quyền không thể đọc tài nguyên của người khác.
- Một request không được tự chọn tenant bằng dữ liệu do caller gửi nếu tenant phải lấy từ danh tính đã xác thực.
- Dữ liệu đầu vào không hợp lệ phải bị từ chối trước khi thay đổi trạng thái.
- Token hết hạn hoặc bị thu hồi không được chấp nhận.
- Một webhook phải được xác minh chữ ký trước khi xử lý.
- Thông tin bí mật không xuất hiện trong response hoặc log.
- Giới hạn tần suất được áp dụng theo định danh hoặc nguồn theo chính sách.

Viết test cho từng hợp đồng trước khi triển khai. Ví dụ phân quyền ở phần đầu kiểm tra owner, người dùng khác, vai trò hỗ trợ và actor thiếu. Sau đó cần integration test qua HTTP để xác nhận authentication middleware tạo Actor đáng tin cậy và controller thực thi policy.

Không nên chỉ kiểm tra giao diện có ẩn nút hay không. Người dùng có thể gọi API trực tiếp. Quyền phải được kiểm tra ở phía server tại mọi đường truy cập liên quan.

## Các lớp kiểm thử bảo mật

| Lớp | Điều cần kiểm tra | Ví dụ |
|---|---|---|
| Unit | Quy tắc xác thực và phân quyền | Owner, role, trạng thái token |
| Integration | Cấu hình và cách thành phần kết nối | Middleware, session, ORM, serialization, security headers |
| API/contract | Ranh giới caller và server | Không đọc được tài nguyên khác tenant |
| SAST | Mẫu lỗi trong mã nguồn | Luồng dữ liệu nguy hiểm, API không an toàn |
| Dependency scanning | Thư viện có lỗ hổng đã biết | Phiên bản dependency và mức độ ảnh hưởng |
| DAST | Hành vi ứng dụng đang chạy | Cấu hình, endpoint và phản hồi bất thường |
| Penetration testing | Chuỗi tấn công và rủi ro kết hợp | Kiểm tra có phạm vi, được ủy quyền và có kiểm soát |

Công cụ quét tự động có thể phát hiện một số vấn đề nhưng cũng có false positive và false negative. Kết quả cần được xem xét theo ngữ cảnh, xác minh khả năng ảnh hưởng và ghi nhận cách xử lý. Một lần scan không có phát hiện không đồng nghĩa ứng dụng an toàn.

## Ví dụ kiểm thử không truy cập chéo tài nguyên

Một API nhận order ID từ URL. Không được tin rằng người dùng có quyền chỉ vì họ biết ID. Unit test policy là lớp đầu tiên; kiểm thử tích hợp phải gọi endpoint bằng token của tài khoản khác và xác nhận server từ chối.

~~~java
@Test
void customerCannotReadAnotherCustomersOrder() {
    String orderId = testData.createOrderFor("customer-A");
    String tokenForB = testData.issueTokenFor("customer-B");

    ApiResponse response = api.getOrder(orderId, tokenForB);

    assertEquals(404, response.statusCode());
}
~~~

Ví dụ dùng 404 để không tiết lộ tài nguyên có tồn tại hay không; API thực tế có thể dùng 403 theo hợp đồng đã chọn. Điều quan trọng là caller không nhận dữ liệu đơn hàng và trạng thái không bị thay đổi.

Ngoài response, có thể xác nhận audit event hoặc log bảo mật được tạo mà không ghi token hay dữ liệu nhạy cảm. Không nên ghi toàn bộ request headers vào log khi chúng có thể chứa credential.

## Bảo mật và hiệu năng có thể xung đột

Một biện pháp bảo mật có thể làm tăng chi phí xử lý; một tối ưu hiệu năng có thể làm yếu ranh giới dữ liệu nếu dùng cache sai cách.

Ví dụ:

- Cache response theo URL nhưng bỏ tenant ID có thể trả dữ liệu của khách hàng khác.
- Tăng thời gian sống của token để giảm truy vấn xác thực có thể kéo dài cửa sổ rủi ro khi token bị lộ.
- Bỏ bước kiểm tra quyền trong batch để tăng tốc có thể cho phép xử lý dữ liệu ngoài phạm vi.
- Ghi log quá nhiều để điều tra hiệu năng có thể làm lộ thông tin nhạy cảm.
- Rate limit quá chặt có thể làm gián đoạn người dùng hợp lệ; quá lỏng có thể không hạn chế được lạm dụng.

Khi thay đổi có ảnh hưởng cả hai mặt, cần viết test cho hợp đồng bảo mật và đo hiệu năng trong cùng bối cảnh đại diện. Không đánh đổi một yêu cầu an toàn đã thống nhất chỉ để đạt một con số benchmark.

## Phối hợp các hoạt động trong một quy trình phát triển

Một workflow theo rủi ro có thể gồm:

1. **Làm rõ yêu cầu và rủi ro:** xác định hành vi, dữ liệu, vai trò, tải dự kiến và phụ thuộc ngoài.
2. **Viết test TDD cho quy tắc rõ:** dùng unit test hoặc property test cho logic xác định.
3. **Chạy exploratory testing:** khám phá giả định chưa rõ và tổ hợp hành vi chưa được mô tả.
4. **Chuyển phát hiện thành test:** tạo regression test trước khi sửa lỗi có thể tái hiện.
5. **Chạy security checks phù hợp:** kiểm tra quyền, input, cấu hình và dependency tại các ranh giới liên quan.
6. **Đo performance khi có rủi ro:** dùng benchmark, load hoặc soak test với dữ liệu và môi trường đại diện.
7. **Tích hợp và xác nhận luồng:** chạy một số integration/E2E test có giá trị cao.
8. **Đánh giá kết quả:** phân loại lỗi, false positive, giới hạn môi trường và rủi ro còn lại.
9. **Lưu bằng chứng:** test tự động, charter, kết quả đo, báo cáo scan và quyết định xử lý.

Không phải bước nào cũng cần chạy cho mọi commit. Vòng unit test thường chạy liên tục; exploratory session được lập theo tính năng hoặc rủi ro; performance và security suite có thể chạy theo thay đổi liên quan, trong CI hoặc trước phát hành. Các kiểm tra bảo vệ dữ liệu và quyền truy cập trọng yếu nên được tự động hóa đủ sớm để không phụ thuộc vào một lần rà soát thủ công cuối cùng.

## Ví dụ áp dụng cho chức năng checkout

Một thay đổi checkout có thể có các rủi ro sau:

| Rủi ro | TDD/kiểm thử tự động | Hoạt động bổ trợ |
|---|---|---|
| Tính tổng sai khi có giảm giá | Unit/property test cho quy tắc giá và trường hợp biên | Exploratory test với nhiều cách thay đổi giỏ hàng |
| Người dùng đọc đơn của tài khoản khác | Unit test policy và API integration test | Security review/DAST cho đường truy cập tài nguyên |
| Checkout chậm khi có nhiều dòng hàng | Unit test giới hạn lô hoặc số lần gọi; integration test truy vấn | Load test theo số người dùng và kích thước giỏ hàng |
| Payment timeout để lại đơn ở trạng thái sai | Unit test state transition và fake gateway | Exploratory test luồng retry; integration test sandbox |
| Gửi sự kiện trùng khi retry | Property/idempotency test | Kiểm thử tích hợp broker và tải lặp |
| Log chứa dữ liệu thanh toán nhạy cảm | Unit/integration test cho masking | Security review log và cấu hình quan sát |

Từ bảng này, nhóm không cần tạo một E2E cho từng hàng. Hãy đặt test ở tầng thấp nhất đủ kiểm tra quy tắc và chỉ thêm E2E cho một số hành trình chính như thanh toán thành công và bị từ chối.

## Đọc kết quả và xử lý phát hiện

Kết quả của các hoạt động có hình thức khác nhau. Hãy thống nhất cách phân loại:

- **Defect:** hành vi thực tế vi phạm hợp đồng hoặc yêu cầu.
- **Risk/observation:** điểm yếu hoặc giả định chưa được xác minh, chưa đủ bằng chứng kết luận là lỗi.
- **Environment issue:** môi trường, dữ liệu hoặc công cụ làm sai lệch kết quả.
- **False positive:** công cụ báo vấn đề nhưng phân tích cho thấy không có đường ảnh hưởng tương ứng.
- **Performance regression:** chỉ số suy giảm vượt ngưỡng hoặc baseline đã thống nhất.
- **Security finding:** lỗ hổng hoặc cấu hình yếu có mức độ và phạm vi ảnh hưởng cần đánh giá.

Mỗi phát hiện nên có điều kiện tái hiện, phiên bản, môi trường, mức độ ảnh hưởng và bằng chứng. Với lỗi có thể tự động hóa, thêm regression test. Với vấn đề hiệu năng, lưu kịch bản tải và baseline. Với phát hiện bảo mật, ghi rõ tài sản, ranh giới, điều kiện khai thác ở mức cần thiết và biện pháp khắc phục.

Không nên đánh dấu mọi cảnh báo của công cụ là lỗi nghiêm trọng, cũng không nên bỏ qua cảnh báo chỉ vì test chức năng đang xanh. Phân tích theo rủi ro và lưu lý do quyết định.

## Tổ chức vòng phản hồi và CI

Một pipeline có thể chia thành các lớp để cân bằng tốc độ và độ bao phủ:

| Giai đoạn | Kiểm tra thường phù hợp | Mục tiêu |
|---|---|---|
| Trong lúc phát triển | Unit, property, component test | Phản hồi nhanh cho logic |
| Trước commit | Unit suite, lint, một số security checks nhẹ | Ngăn lỗi rõ ràng đi tiếp |
| Pull request | Unit, integration, contract, SAST và dependency scan | Kiểm tra thay đổi cùng ranh giới |
| Build định kỳ hoặc trước phát hành | E2E trọng yếu, DAST, load/performance suite theo rủi ro | Xác nhận hành trình, bảo mật và tải |
| Theo lịch hoặc sau thay đổi lớn | Soak, stress, penetration test có phạm vi | Tìm rủi ro dài hạn và chuỗi lỗi phức tạp |

Tổ chức pipeline theo chi phí không có nghĩa là trì hoãn mọi kiểm tra quan trọng. Nếu thay đổi liên quan trực tiếp đến authentication, authorization hoặc xử lý dữ liệu nhạy cảm, security checks phù hợp cần chạy trong chính pull request đó. Nếu thay đổi thuật toán ảnh hưởng lớn đến truy vấn hoặc độ phức tạp, cần đo performance sớm trước khi hợp nhất.

## Những lỗi thường gặp khi phối hợp

- **Chỉ dựa vào TDD:** các ví dụ đã biết được kiểm tra tốt nhưng hành vi bất ngờ và rủi ro hệ thống có thể bị bỏ sót.
- **Chỉ exploratory testing thủ công:** lỗi đã phát hiện có thể tái xuất hiện nếu không được chuyển thành regression test.
- **Chỉ đo thời gian trung bình:** percentile cao và tỷ lệ lỗi dưới tải có thể bị che khuất.
- **Đặt ngưỡng hiệu năng tùy ý:** test báo đỏ/xanh mà không phản ánh SLO hoặc tải thực tế.
- **Chỉ chạy security scan trước phát hành:** lỗi phân quyền hoặc input handling có thể tồn tại qua nhiều thay đổi.
- **Tin rằng UI ẩn chức năng là đủ bảo mật:** API vẫn có thể bị gọi trực tiếp.
- **Tự động hóa mọi khám phá thành E2E:** suite chậm, khó chẩn đoán và dễ chập chờn.
- **Dùng dữ liệu production không kiểm soát:** có nguy cơ lộ thông tin và tác dụng phụ ngoài ý muốn.
- **Bỏ qua false positive hoặc false negative:** kết quả công cụ không được xem xét theo ngữ cảnh.
- **Để kết quả không có người xử lý:** phát hiện được ghi lại nhưng không chuyển thành quyết định hoặc thay đổi.

## Danh sách rà soát trước khi hoàn tất một tính năng

- Quy tắc nghiệp vụ xác định đã có test theo TDD.
- Invariant và trường hợp biên quan trọng đã được kiểm tra.
- Có charter khám phá cho những hành vi hoặc luồng chưa rõ.
- Phát hiện khám phá có bước tái hiện và được phân loại.
- Lỗi có thể tái hiện đã được chuyển thành regression test phù hợp.
- SLO và tải đại diện được xác định nếu hiệu năng là rủi ro.
- Performance test đo percentile, throughput, lỗi và tài nguyên cần thiết.
- Quyền truy cập được kiểm tra ở server và API, không chỉ ở giao diện.
- Dữ liệu nhạy cảm, token, log và phụ thuộc được xem xét theo ranh giới tin cậy.
- Security findings được xác minh và có quyết định xử lý.
- Integration/E2E test tập trung vào một số luồng phối hợp quan trọng.
- Dữ liệu thử nghiệm và môi trường được cô lập, có thể tái tạo.
- CI chạy các kiểm tra phù hợp với loại thay đổi và mức rủi ro.
- Rủi ro còn lại và giới hạn môi trường được ghi nhận rõ.

TDD tạo nền tảng phản hồi nhanh cho các quy tắc có thể mô tả bằng ví dụ và thuộc tính. Kiểm thử khám phá giúp tìm những hành vi chưa được dự đoán; kiểm thử hiệu năng cho biết hệ thống hoạt động ra sao dưới tải; kiểm thử bảo mật xác nhận các ranh giới tin cậy và quyền truy cập. Khi chọn mức kiểm thử theo rủi ro, chuyển phát hiện thành regression test và đặt mỗi hoạt động ở tầng phù hợp, nhóm có thể giữ vòng Red–Green–Refactor nhanh mà vẫn có bằng chứng thực tế về chất lượng toàn hệ thống.
