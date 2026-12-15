# Bổ sung ca mới khi phát hiện quy tắc hoặc rủi ro trong lúc lập trình

Trong Test-Driven Development (TDD), danh sách kiểm thử là nơi ghi lại những hành vi và rủi ro mà nhóm cần bảo vệ bằng test. Danh sách này không chỉ được lập khi phân tích yêu cầu. Trong lúc đọc mã, viết test hoặc triển khai một thay đổi, ta thường phát hiện thêm quy tắc chưa được nói rõ, trường hợp biên, phụ thuộc có thể lỗi hoặc trạng thái bất thường. Khi phát hiện một tình huống có thể làm thay đổi kết quả hay gây thiệt hại, hãy đánh giá nó và bổ sung ca kiểm thử phù hợp.

Một ca mới giúp biến phát hiện vừa có được thành bằng chứng có thể chạy lại. Nếu đó là lỗi đang tồn tại, test hồi quy phải tái hiện lỗi trước khi sửa và tiếp tục xanh sau khi sửa. Nếu đó là quy tắc mới, test mô tả kết quả mong muốn trước khi viết phần xử lý. Qua thời gian, bộ test giữ lại kiến thức của nhóm và giúp những thay đổi sau không vô tình phá vỡ hành vi đã thống nhất.

Không phải mọi ý tưởng xuất hiện trong lúc lập trình đều cần trở thành test. Hãy ưu tiên tình huống có căn cứ từ yêu cầu, dữ liệu thực tế, lỗi đã gặp, phụ thuộc hệ thống hoặc hậu quả đáng kể. Test nên bảo vệ một quy tắc hoặc rủi ro cụ thể và có kết quả mong đợi rõ ràng.

## 1. Khi nào cần bổ sung một ca kiểm thử?

Hãy xem xét thêm ca khi một trong các tín hiệu sau xuất hiện:

| Tín hiệu phát hiện | Câu hỏi cần đặt ra | Ví dụ |
|---|---|---|
| Yêu cầu được làm rõ | Có điều kiện hoặc ngoại lệ nào chưa được mô tả? | Phiếu giảm giá hết hạn vào đầu ngày hết hạn hay cuối ngày? |
| Giá trị biên | Kết quả có đổi tại một ngưỡng cụ thể không? | Số lượng đặt bằng tồn kho hiện tại có được chấp nhận? |
| Dữ liệu không hợp lệ | Hệ thống phải từ chối dữ liệu nào? | Số lượng bằng 0, số âm hoặc mã hàng rỗng. |
| Lỗi đã tái hiện | Có thể giữ lại điều kiện gây lỗi bằng một test không? | Đơn hàng bị tính phí hai lần khi yêu cầu được gửi lại. |
| Phụ thuộc bên ngoài | Hành vi ra sao khi phụ thuộc trả lỗi hoặc chậm? | Kho dữ liệu timeout khi lưu đơn. |
| Trạng thái và thứ tự | Thao tác trước ảnh hưởng thế nào đến thao tác sau? | Hủy một lượt giữ hàng đã hết hạn. |
| Tính đồng thời | Hai yêu cầu cùng lúc có thể làm sai bất biến không? | Hai khách cùng giữ đơn vị hàng cuối cùng. |
| Quyền và dữ liệu nhạy cảm | Có đường đi nào làm lộ hoặc sửa dữ liệu trái quyền? | Người dùng truy cập đơn hàng của tài khoản khác. |
| Khác biệt môi trường | Kết quả có phụ thuộc múi giờ, locale hoặc hệ điều hành? | Ngày hết hạn được diễn giải sai khi chạy ở múi giờ khác. |

Một dấu hiệu quan trọng là câu hỏi “điều gì xảy ra nếu...?” xuất hiện trong lúc lập trình. Đừng bỏ qua câu hỏi chỉ vì yêu cầu ban đầu chưa nhắc đến nó. Hãy kiểm tra xem đó là quy tắc thuộc phạm vi sản phẩm, rủi ro kỹ thuật cần kiểm soát hay giả định không cần xử lý trong thay đổi hiện tại.

## 2. Quy trình thêm ca mới ngay trong lúc lập trình

Khi phát hiện một quy tắc hoặc rủi ro, có thể đi theo quy trình sau:

1. **Ghi lại tình huống:** mô tả điều kiện, hành động và kết quả quan sát được bằng ngôn ngữ nghiệp vụ. Tránh chỉ ghi “test thêm trường hợp lỗi”.
2. **Xác định nguồn phát hiện:** yêu cầu được làm rõ, lỗi tái hiện, code review, log vận hành, phản hồi người dùng hay giới hạn của một phụ thuộc.
3. **Đánh giá tác động:** nếu tình huống xảy ra, mức độ ảnh hưởng là gì, khả năng xuất hiện ra sao và có thể phát hiện bằng cách nào?
4. **Chọn tầng kiểm thử:** quyết định quy tắc thuộc unit test, tương tác giữa các thành phần thuộc integration test, hợp đồng dịch vụ thuộc contract test hay luồng người dùng cần end-to-end test.
5. **Viết test có thể quan sát:** chuẩn bị dữ liệu khiến tình huống xảy ra và xác nhận kết quả mong đợi qua giao diện công khai.
6. **Chạy test:** nếu đang mô tả lỗi hoặc hành vi chưa có, xác nhận test thất bại đúng lý do. Nếu test đã xanh ngay, kiểm tra xem hành vi đã được hỗ trợ, dữ liệu chưa kích hoạt điều kiện hay assertion chưa đủ nhạy.
7. **Sửa hoặc hoàn thiện mã:** thực hiện thay đổi nhỏ để test chuyển xanh, sau đó chạy lại các test liên quan.
8. **Giữ lại ca kiểm thử:** đặt tên rõ, đưa vào bộ test phù hợp và cập nhật ghi chú hoặc danh sách rủi ro nếu nhóm đang quản lý chúng riêng.

```mermaid
flowchart TD
    A[Phát hiện quy tắc hoặc rủi ro] --> B[Mô tả điều kiện và hậu quả]
    B --> C{Có thuộc phạm vi cần bảo vệ?}
    C -->|Không| D[Ghi nhận giả định hoặc chuyển yêu cầu]
    C -->|Có| E[Chọn tầng và dữ liệu kiểm thử]
    E --> F[Viết ca kiểm thử]
    F --> G[Chạy và xác nhận kết quả]
    G --> H{Hành vi đạt yêu cầu?}
    H -->|Chưa| I[Sửa mã hoặc làm rõ yêu cầu]
    I --> G
    H -->|Rồi| J[Giữ test trong bộ hồi quy]
```

Nếu chưa đủ thông tin để quyết định kết quả mong đợi, hãy ghi rõ câu hỏi và người cần xác nhận. Không tự chọn một quy tắc nghiệp vụ chỉ vì cách triển khai hiện tại thuận tiện hơn. Test cho một giả định sai có thể biến lỗi thành hợp đồng khó thay đổi.

## 3. Mô tả ca kiểm thử đủ rõ để người khác chạy lại

Một ca kiểm thử hữu ích phải cho người đọc biết:

- **Điều kiện ban đầu:** dữ liệu, trạng thái và cấu hình của hệ thống trước hành động.
- **Hành động:** thao tác hoặc lời gọi API đang được kiểm tra.
- **Kết quả mong đợi:** giá trị trả về, trạng thái, lỗi hoặc tác động phụ phải quan sát được.
- **Lý do cần ca này:** quy tắc mới, ranh giới, lỗi cũ hay rủi ro cần giảm.
- **Tầng kiểm thử:** unit, integration, contract hay end-to-end.

Ví dụ mô tả ngắn:

| Thành phần | Mô tả |
|---|---|
| Tình huống | Hai yêu cầu cùng giữ đơn vị hàng cuối cùng. |
| Điều kiện | SKU `SKU-01` chỉ còn một đơn vị có thể bán. |
| Hành động | Hai yêu cầu giữ một đơn vị được xử lý đồng thời. |
| Kết quả mong đợi | Chỉ một yêu cầu thành công; tồn kho không âm và không có hai lượt giữ hợp lệ cho cùng một đơn vị. |
| Lý do | Tránh bán vượt tồn kho khi có truy cập đồng thời. |
| Tầng | Integration test với cơ chế lưu trữ và đồng bộ thực tế. |

Đặt tên test theo điều kiện và kết quả, ví dụ `allowsOnlyOneReservationForTheLastUnit`. Tên này nói rõ quy tắc được bảo vệ hơn `testConcurrentReservation` hoặc `testErrorCase`.

## 4. Ví dụ: phát hiện thêm quy tắc khi làm chức năng giữ hàng

Giả sử chức năng ban đầu chỉ có yêu cầu: khách hàng có thể giữ một số lượng sản phẩm nếu kho còn đủ hàng. Khi triển khai, nhóm nhận ra còn nhiều câu hỏi ảnh hưởng trực tiếp đến tính đúng đắn:

- Số lượng bằng 0 hoặc số âm có hợp lệ không?
- Giữ đúng bằng số lượng còn lại có thành công không?
- Nếu yêu cầu lớn hơn tồn kho một đơn vị thì hệ thống phản hồi thế nào?
- Hai yêu cầu đồng thời tranh đơn vị cuối cùng có thể cùng thành công không?
- Nếu cùng một yêu cầu được gửi lại sau timeout, có tạo thêm lượt giữ không?
- Nếu lưu lượt giữ thất bại, tồn kho có bị giảm mà không có lượt giữ tương ứng không?

Các câu hỏi này trở thành những ca cần đánh giá và bổ sung vào danh sách:

| Mã | Ca kiểm thử | Kết quả mong đợi | Mức ưu tiên gợi ý | Tầng |
|---|---|---|---|---|
| R01 | Giữ số lượng dương khi kho đủ hàng | Tạo lượt giữ và giảm lượng có thể bán đúng số lượng. | Cao | Unit / integration |
| R02 | Giữ số lượng bằng 0 | Từ chối đầu vào; tồn kho không đổi. | Cao | Unit |
| R03 | Giữ số lượng âm | Từ chối đầu vào; tồn kho không đổi. | Cao | Unit |
| R04 | Giữ đúng bằng lượng tồn | Thành công; lượng còn lại bằng 0. | Cao | Unit |
| R05 | Giữ nhiều hơn lượng tồn một đơn vị | Từ chối vì không đủ hàng; tồn kho không đổi. | Cao | Unit |
| R06 | Hai yêu cầu tranh đơn vị cuối cùng | Tối đa một yêu cầu thành công; tồn kho không âm. | Cao | Integration |
| R07 | Gửi lại cùng khóa yêu cầu sau timeout | Trả lại kết quả của lần xử lý trước theo hợp đồng idempotency. | Cao nếu hỗ trợ retry | Integration |
| R08 | Lưu lượt giữ thất bại | Không để tồn kho và lượt giữ rơi vào trạng thái không nhất quán. | Cao | Integration |

Mức ưu tiên trong bảng chỉ là ví dụ. Nhóm cần điều chỉnh theo giá trị nghiệp vụ, xác suất, mức độ ảnh hưởng và phạm vi thay đổi thực tế. Không phải mọi chức năng giữ hàng đều có cùng yêu cầu về retry hoặc xử lý đồng thời.

### Kiểm tra dữ liệu đầu vào và ranh giới bằng JUnit 5

Giả sử API có phương thức `reserve(sku, quantity)` và ném `IllegalArgumentException` khi số lượng không dương. Ta có thể viết test tham số cho các giá trị không hợp lệ:

```java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class InventoryServiceTest {
    private final InMemoryInventory inventory = new InMemoryInventory();
    private final InventoryService service = new InventoryService(inventory);

    @ParameterizedTest
    @ValueSource(ints = {0, -1})
    void rejectsNonPositiveQuantity(int quantity) {
        inventory.setAvailable("SKU-01", 5);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.reserve("SKU-01", quantity)
        );

        assertEquals(5, inventory.available("SKU-01"));
    }

    @Test
    void allowsReservationEqualToAvailableQuantity() {
        inventory.setAvailable("SKU-01", 5);

        service.reserve("SKU-01", 5);

        assertEquals(0, inventory.available("SKU-01"));
    }
}
```

`InMemoryInventory` là fake lưu dữ liệu trong bộ nhớ; các phương thức trong ví dụ minh họa cách chuẩn bị và quan sát tồn kho. Trong dự án thật, hãy dùng fixture hoặc test data builder theo quy ước hiện có. Test đầu tiên xác nhận cả lỗi lẫn bất biến rằng đầu vào không hợp lệ không làm thay đổi tồn kho. Test thứ hai bảo vệ ranh giới chính xác: yêu cầu bằng lượng có sẵn vẫn được chấp nhận.

### Phân biệt test đơn vị và test tích hợp

Fake trong bộ nhớ phù hợp để kiểm tra quy tắc như số lượng phải dương hoặc không được giữ vượt lượng tồn. Tuy nhiên, nó không chứng minh cơ chế khóa, transaction hoặc câu lệnh cập nhật có điều kiện trong cơ sở dữ liệu hoạt động đúng khi nhiều yêu cầu đến cùng lúc.

Ca R06 cần chạy qua adapter lưu trữ thật hoặc môi trường tích hợp tương đương. Test nên khởi tạo một đơn vị tồn kho, phát hai yêu cầu đồng thời và xác nhận chỉ một yêu cầu nhận được kết quả thành công. R08 cũng cần kiểm tra ranh giới transaction: khi ghi lượt giữ thất bại, thay đổi tồn kho phải được rollback hoặc xử lý bù theo hợp đồng đã chọn.

Không nên dùng unit test để giả lập toàn bộ cơ chế đồng thời rồi kết luận hệ thống thật an toàn. Chọn tầng kiểm thử theo nơi rủi ro thực sự xuất hiện.

## 5. Ưu tiên ca mới theo mức độ rủi ro

Danh sách kiểm thử có thể tăng nhanh nếu mọi khả năng được ghi lại mà không đánh giá. Hãy ưu tiên dựa trên hậu quả và xác suất:

| Tiêu chí | Câu hỏi đánh giá |
|---|---|
| Mức độ ảnh hưởng | Nếu lỗi xảy ra, có mất tiền, mất dữ liệu, vi phạm quyền hoặc gián đoạn quy trình quan trọng không? |
| Khả năng xảy ra | Điều kiện này có thường gặp, dễ kích hoạt hoặc từng xuất hiện trong vận hành không? |
| Khó phát hiện | Lỗi có thể âm thầm làm sai dữ liệu mà không tạo cảnh báo không? |
| Phạm vi thay đổi | Mã vừa sửa có ảnh hưởng đến nhiều caller, dữ liệu cũ hoặc dịch vụ khác không? |
| Chi phí kiểm thử | Có thể kiểm tra ổn định ở unit test hay cần môi trường tích hợp chuyên biệt? |

Một lỗi từng xảy ra thường đáng được giữ lại bằng test hồi quy, đặc biệt nếu hậu quả lớn. Một trường hợp hiếm nhưng có thể làm mất dữ liệu hoặc tính phí sai cũng có thể được ưu tiên cao. Ngược lại, một biến thể đầu vào không có khác biệt về quy tắc và hậu quả có thể được bao phủ bởi một test tham số hoặc một lớp tương đương thay vì tạo test riêng.

Có thể dùng ba mức đơn giản:

- **Cao:** ảnh hưởng đến dữ liệu, tiền, quyền truy cập, an toàn hoặc luồng cốt lõi; lỗi từng xuất hiện; hoặc thay đổi có rủi ro lớn.
- **Trung bình:** ảnh hưởng đến luồng phụ, trường hợp biên có khả năng xảy ra hoặc phụ thuộc quan trọng nhưng có cơ chế phục hồi.
- **Thấp:** trường hợp ít khả năng xảy ra, hậu quả nhỏ và đã được bảo vệ bởi kiểm tra khác.

Mức ưu tiên giúp sắp xếp công việc, không thay thế quyết định chuyên môn. Nếu một ca cần xác nhận quy tắc nghiệp vụ, hãy làm rõ với chủ sở hữu yêu cầu trước khi chốt kết quả mong đợi.

## 6. Tránh tạo nhiều test trùng lặp

Khi phát hiện thêm một ví dụ, hãy kiểm tra bộ test hiện có để xem hành vi đã được bao phủ chưa. Nếu một test hiện tại đã kiểm tra đúng quy tắc nhưng dữ liệu chưa đại diện cho ranh giới mới, có thể mở rộng test tham số hoặc bổ sung một giá trị vào bộ dữ liệu.

Ví dụ, nếu đã có test kiểm tra phí vận chuyển dưới và trên ngưỡng, việc thêm giá trị đúng tại ngưỡng có thể là một dòng mới trong `@CsvSource` thay vì một lớp test khác. Tuy nhiên, nếu trường hợp mới có tiền điều kiện hoặc kết quả khác biệt đáng kể, hãy tạo test riêng để tên test giải thích rõ hành vi.

Một số nguyên tắc giúp danh sách gọn:

- Một test nên có một mục tiêu hành vi chính.
- Dùng parameterized test khi nhiều đầu vào kiểm tra cùng một quy tắc.
- Không tạo test chỉ để tăng số lượng hoặc phần trăm coverage.
- Loại bỏ test trùng lặp khi chúng xác nhận cùng một hợp đồng ở cùng tầng và không cung cấp thêm khả năng chẩn đoán.
- Giữ test ở tầng thấp nhất có thể kiểm tra rủi ro một cách đáng tin cậy; thêm test tầng cao khi cần xác nhận tích hợp thực tế.

Không gộp những tình huống khác nhau chỉ vì chúng cùng ném một ngoại lệ. Ví dụ, đầu vào âm và dịch vụ thanh toán timeout có nguyên nhân, trách nhiệm và cách xử lý khác nhau. Chúng cần được mô tả riêng dù có thể cùng kết thúc bằng một test thất bại.

## 7. Dùng lớp tương đương và phân tích giá trị biên

Khi phát hiện một quy tắc mới, hãy xác định các nhóm đầu vào được xử lý theo cùng cách, sau đó chọn đại diện và điểm biên. Cách này giúp bao phủ hành vi quan trọng mà không phải thử mọi giá trị.

Giả sử số lượng giữ hàng phải lớn hơn 0 và không vượt quá lượng có thể bán `available`:

| Lớp đầu vào | Giá trị đại diện | Kết quả |
|---|---:|---|
| Không hợp lệ: nhỏ hơn 0 | -1 | Từ chối |
| Không hợp lệ: bằng 0 | 0 | Từ chối |
| Hợp lệ: nhỏ hơn tồn kho | 4 khi có 5 | Chấp nhận |
| Hợp lệ: bằng tồn kho | 5 khi có 5 | Chấp nhận |
| Không hợp lệ: vượt tồn kho | 6 khi có 5 | Từ chối |

Nếu quy tắc thay đổi theo vai trò người dùng, trạng thái đơn hàng hoặc loại sản phẩm, hãy xem xét các chiều dữ liệu độc lập và tổ hợp có rủi ro cao. Có thể dùng kiểm thử theo cặp (pairwise) hoặc ma trận quyết định để chọn tổ hợp đại diện. Không cần tạo toàn bộ tích Descartes của mọi giá trị nếu nhiều tổ hợp không có ý nghĩa nghiệp vụ.

## 8. Cập nhật danh sách khi sửa lỗi

Khi một lỗi được phát hiện trong lúc lập trình, quy trình nên giữ lại nguyên nhân và kết quả đúng:

1. Tái hiện lỗi bằng một test nhỏ nhất có thể.
2. Xác nhận test thất bại trên phiên bản đang có vì assertion mô tả đúng lỗi.
3. Nếu cần, ghi thêm điều kiện môi trường hoặc dữ liệu giúp tái hiện.
4. Sửa mã và chạy test mới để xác nhận lỗi đã được khắc phục.
5. Chạy các test liên quan để phát hiện tác động ngoài dự kiến.
6. Giữ test hồi quy trong bộ test lâu dài và đặt tên theo hành vi đã sửa.

Ví dụ: người dùng gửi cùng một yêu cầu thanh toán hai lần do lần đầu bị timeout ở phía client. Nếu hệ thống tạo hai giao dịch, hãy viết test dùng cùng một khóa idempotency và xác nhận chỉ có một giao dịch được tạo. Sau khi sửa, test này bảo vệ hợp đồng retry trong các lần thay đổi tiếp theo.

Nếu lỗi chỉ xuất hiện khi nhiều thành phần kết hợp, test tái hiện nên đặt ở tầng tích hợp phù hợp. Có thể thêm unit test cho logic liên quan, nhưng không thay thế bằng chứng tái hiện ở tầng phát sinh lỗi.

## 9. Quản lý danh sách kiểm thử trong nhóm

Danh sách kiểm thử có thể nằm trong mã test, test management tool hoặc tài liệu của nhóm. Dù dùng công cụ nào, thông tin cần đủ để người khác hiểu vì sao ca tồn tại và cách xác nhận nó.

Một bản ghi gọn có thể gồm:

| Trường | Nội dung |
|---|---|
| ID / tên | Định danh ổn định hoặc tên test có ý nghĩa. |
| Quy tắc / rủi ro | Điều gì cần được bảo vệ. |
| Điều kiện | Dữ liệu và trạng thái ban đầu. |
| Kết quả mong đợi | Hành vi có thể quan sát và xác nhận. |
| Tầng | Unit, integration, contract hoặc end-to-end. |
| Ưu tiên | Mức ảnh hưởng và khả năng xảy ra. |
| Trạng thái | Chưa viết, đang thực hiện, đã tự động hóa hoặc cần xem xét lại. |
| Nguồn | Yêu cầu, lỗi, phản hồi vận hành hoặc quyết định thiết kế. |

Nếu test đã nằm trong mã nguồn, không cần duy trì một bảng thủ công sao chép toàn bộ tên test và trạng thái chạy. Tài liệu nên bổ sung thông tin mà mã test không thể hiện rõ, như lý do rủi ro, quyết định nghiệp vụ hoặc liên kết tới yêu cầu. Tránh để hai nguồn cùng ghi một trạng thái nhưng nhanh chóng lệch nhau.

Khi review thay đổi, người review có thể hỏi: quy tắc mới đã có test chưa, rủi ro vừa phát hiện đã được ghi nhận chưa, test có chạy ở tầng phù hợp không và kết quả mong đợi có được xác nhận bởi yêu cầu không? Những câu hỏi này giúp danh sách phản ánh hiểu biết hiện tại của nhóm.

## 10. Giữ ca kiểm thử ổn định và có giá trị lâu dài

Một test mới cần đáng tin cậy để nhóm có thể chạy thường xuyên:

- **Dữ liệu xác định:** dùng fixture, builder hoặc fake có kết quả ổn định; không phụ thuộc dữ liệu bên ngoài thay đổi bất ngờ.
- **Không phụ thuộc thứ tự chạy:** mỗi test tự chuẩn bị trạng thái và dọn dẹp tài nguyên cần thiết.
- **Không chờ tùy tiện:** tránh `Thread.sleep`; dùng clock giả, đồng hồ cố định hoặc cơ chế đồng bộ phù hợp.
- **Assertion qua hợp đồng:** kiểm tra kết quả công khai và bất biến quan trọng, không khóa chặt cấu trúc nội bộ.
- **Thông báo có ích:** khi test thất bại, tên và assertion cho biết điều kiện nào không đạt.
- **Tốc độ phù hợp với tầng:** unit test chạy nhanh; test tích hợp có thể chạy ở pipeline phù hợp nhưng phải được duy trì và thực thi có chủ đích.

Nếu test mới chập chờn, hãy xử lý nguyên nhân không ổn định trước khi coi nó là bằng chứng đáng tin cậy. Một test flaky bị bỏ qua thường xuyên sẽ làm giảm niềm tin vào cả bộ test và khiến lỗi thật khó được chú ý.

## 11. Khi nào không nên thêm test ngay?

Có những phát hiện cần được làm rõ trước khi biến thành test:

- **Yêu cầu chưa được quyết định:** ví dụ nhóm chưa thống nhất ngày hết hạn tính theo múi giờ nào. Hãy ghi câu hỏi và xin quyết định từ chủ sở hữu nghiệp vụ.
- **Ngoài phạm vi thay đổi:** một ý tưởng cải tiến chưa có yêu cầu hoặc rủi ro thực tế có thể được ghi vào backlog thay vì mở rộng phạm vi hiện tại.
- **Không thể quan sát kết quả:** nếu chỉ kiểm tra một chi tiết nội bộ không tạo ra khác biệt hành vi, hãy cân nhắc test có đang bảo vệ điều cần thiết không.
- **Đã được bao phủ đầy đủ:** nếu ca mới chỉ lặp lại cùng dữ liệu và cùng kết quả ở cùng tầng, cập nhật test hiện tại hoặc không thêm gì.
- **Giả định sai:** nếu tình huống dựa trên cách triển khai tạm thời chứ không phải hợp đồng, đừng biến nó thành quy tắc sản phẩm.

Không thêm test ngay không có nghĩa là bỏ quên rủi ro. Hãy ghi lại câu hỏi, giả định hoặc công việc cần theo dõi ở nơi phù hợp và xác định ai sẽ quyết định. Khi quy tắc được làm rõ, bổ sung test trước khi hoàn tất thay đổi chịu ảnh hưởng.

## 12. Checklist thực hành khi phát hiện quy tắc hoặc rủi ro mới

Trước khi kết thúc một thay đổi, hãy tự kiểm tra:

- [ ] Tôi đã xem xét các giá trị biên, dữ liệu không hợp lệ và trạng thái liên quan chưa?
- [ ] Có lỗi hoặc giả định nào vừa được phát hiện trong lúc triển khai cần được giữ lại không?
- [ ] Ca mới có điều kiện ban đầu và kết quả mong đợi rõ ràng không?
- [ ] Tôi đã chọn đúng tầng kiểm thử cho nơi rủi ro phát sinh chưa?
- [ ] Test thất bại đúng lý do trước khi sửa, nếu đang tái hiện lỗi hoặc hành vi mới chưa được hỗ trợ chưa?
- [ ] Sau khi sửa, test mới và các test liên quan đều chạy đạt chưa?
- [ ] Test có ổn định, độc lập và kiểm tra hợp đồng thay vì chi tiết nội bộ không?
- [ ] Danh sách hoặc tài liệu rủi ro của nhóm đã được cập nhật nếu cần chưa?

Khi nhóm bổ sung test ngay lúc phát hiện quy tắc hoặc rủi ro, kiến thức không còn chỉ nằm trong trí nhớ của người đang lập trình. Mỗi ca được đặt đúng tầng, có lý do và kết quả mong đợi rõ ràng sẽ trở thành một phần của bộ hồi quy. Điều đó giúp nhóm phát hiện sai lệch sớm, giữ lại bài học từ lỗi đã gặp và thay đổi mã an toàn hơn theo chu trình Red–Green–Refactor.
