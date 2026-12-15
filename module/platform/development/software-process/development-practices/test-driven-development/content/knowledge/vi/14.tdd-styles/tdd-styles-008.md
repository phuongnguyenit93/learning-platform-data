# Tránh biến lựa chọn phong cách thành quy tắc áp dụng cứng cho mọi bài toán

Test-Driven Development (TDD) có một nhịp cốt lõi: viết kiểm thử trước để làm rõ hành vi, quan sát kiểm thử thất bại (Red), triển khai vừa đủ để kiểm thử đạt (Green), rồi cải thiện thiết kế khi vẫn giữ hành vi đúng (Refactor). Trong nhịp đó, nhóm có thể chọn nhiều cách tổ chức công việc: bắt đầu từ bên ngoài hay bên trong, kiểm tra trạng thái hay tương tác, dùng đối tượng thật hay test double, viết test đơn vị trước hay làm rõ tiêu chí chấp nhận trước.

Các lựa chọn này thường được gọi là phong cách TDD. Chúng giúp nhóm xử lý những loại bài toán và mức độ bất định khác nhau. Tuy nhiên, một phong cách chỉ là cách tiếp cận phù hợp trong một bối cảnh. Nếu biến nó thành quy tắc cứng như “luôn mock mọi phụ thuộc”, “không bao giờ dùng mock”, “luôn bắt đầu từ acceptance test” hoặc “mọi chức năng phải đi từ domain ra ngoài”, nhóm có thể tạo thêm công việc mà không cải thiện chất lượng phản hồi.

Bài học này giúp nhận diện các trục lựa chọn phổ biến, hiểu lợi ích và giới hạn của từng cách, rồi chọn hoặc kết hợp phong cách theo hành vi cần xây dựng, rủi ro và kiến trúc thực tế.

## 1. Điều gì làm nên TDD, điều gì chỉ là lựa chọn phong cách?

Không nên nhầm nhịp TDD với cách tổ chức một vòng làm việc. Những yếu tố cốt lõi vẫn giữ nguyên:

- Kiểm thử diễn đạt một hành vi hoặc quy tắc có ý nghĩa.
- Kiểm thử được chạy và cung cấp phản hồi thực tế.
- Red xảy ra vì hành vi chưa được đáp ứng, không phải vì test runner hoặc môi trường bị lỗi.
- Mã sản xuất được viết vừa đủ để đạt Green.
- Refactor cải thiện cấu trúc trong khi các hành vi đã được bảo vệ vẫn đúng.

Phong cách quyết định cách nhóm tiếp cận những việc đó. Chẳng hạn, nhóm có thể bắt đầu bằng một test ở ranh giới use case rồi lần lượt đi vào domain; hoặc bắt đầu với một quy tắc domain nhỏ rồi kết nối nó vào use case sau. Cả hai vẫn có thể là TDD nếu test dẫn dắt thiết kế và nhóm duy trì phản hồi Red–Green–Refactor.

Một số trục lựa chọn thường gặp:

| Trục lựa chọn | Các hướng thường thấy | Câu hỏi cần trả lời |
|---|---|---|
| Hướng phát triển | Inside-out hoặc outside-in | Nên làm rõ quy tắc cốt lõi trước hay luồng sử dụng trước? |
| Cách cô lập cộng tác viên | Classical/state-based hoặc London/mockist | Nên kiểm tra kết quả trạng thái hay tương tác giữa các thành phần? |
| Phạm vi phản hồi | Unit, component, integration hoặc acceptance | Cần phản hồi nhanh ở một đơn vị hay xác nhận cả hành vi xuyên hệ thống? |
| Cách làm rõ yêu cầu | TDD, ATDD, BDD kết hợp | Nhóm cần ví dụ thực thi, tiêu chí chấp nhận hay ngôn ngữ nghiệp vụ chung? |
| Mức độ cộng tác | Làm việc cá nhân, lập trình cặp, nhóm ba vai trò | Ai cần tham gia để làm rõ quy tắc và phản hồi? |

Các trục này có thể kết hợp. Ví dụ, nhóm có thể dùng outside-in để bắt đầu từ một hành vi checkout, dùng mock ở ranh giới cổng thanh toán, rồi dùng test trạng thái cho domain order bên trong. Không cần chọn một nhãn duy nhất cho toàn bộ module.

## 2. Inside-out và outside-in: bắt đầu từ đâu?

Hai hướng này mô tả điểm bắt đầu và cách mở rộng phạm vi thiết kế.

### Inside-out: bắt đầu từ quy tắc cốt lõi

Inside-out thường bắt đầu bằng một quy tắc nhỏ trong domain hoặc một thành phần thuần logic. Sau khi quy tắc có test và implementation, nhóm mở rộng ra dịch vụ ứng dụng, repository, API hoặc giao diện.

Ví dụ, với chức năng giữ hàng, nhóm có thể bắt đầu từ quy tắc:

- Số lượng yêu cầu phải dương.
- Không được giữ vượt số lượng khả dụng.
- Khi giữ thành công, số lượng khả dụng giảm tương ứng.

Test đầu tiên có thể kiểm tra đối tượng Stock độc lập với cơ sở dữ liệu và API. Sau đó nhóm mới kết nối quy tắc này vào use case đặt hàng.

**Điểm mạnh:** phản hồi nhanh, tập trung vào nghiệp vụ và ít phụ thuộc. Cách này phù hợp khi quy tắc domain tương đối rõ và có thể kiểm tra độc lập.

**Giới hạn:** nếu yêu cầu chưa rõ ở cấp luồng sử dụng, nhóm có thể xây một domain model đẹp nhưng không đáp ứng cách người dùng thực sự thao tác. Cũng có nguy cơ tạo ra abstraction chưa cần thiết trước khi hiểu use case.

### Outside-in: bắt đầu từ hành vi bên ngoài

Outside-in thường bắt đầu bằng một test ở ranh giới mà người dùng hoặc thành phần gọi quan sát được, ví dụ API, use case hoặc một acceptance scenario. Test ban đầu có thể thất bại vì các thành phần bên trong chưa tồn tại. Nhóm lần lượt xác định các collaborator và triển khai các phần cần thiết.

Ví dụ, bắt đầu bằng hành vi “khi khách hàng checkout với giỏ hàng hợp lệ và thanh toán được chấp nhận, đơn hàng được xác nhận”. Từ test này, nhóm có thể nhận ra cần một CheckoutService, một cổng kho và một cổng thanh toán. Các quy tắc nhỏ hơn được bổ sung bằng test ở lớp domain hoặc component.

**Điểm mạnh:** giữ thiết kế gắn với luồng sử dụng và giúp nhận ra ranh giới giữa các thành phần sớm. Cách này hữu ích khi yêu cầu tập trung vào một quy trình nhiều bước hoặc cần phối hợp nhiều thành phần.

**Giới hạn:** test ở phạm vi rộng có thể cần nhiều setup và test double, phản hồi chậm hơn unit test. Nếu bắt đầu quá cao, lỗi có thể khó định vị. Cần chia nhỏ vòng lặp để không xây cả hệ thống trước khi nhận được Green đầu tiên.

### Không cần chọn một hướng cho toàn bộ dự án

Một use case có thể bắt đầu outside-in để xác định giao diện và ranh giới, sau đó inside-out để phát triển quy tắc domain. Một bài toán thuật toán có thể bắt đầu inside-out vì hành vi cốt lõi đã rõ. Một thay đổi giao diện công khai có thể cần acceptance test đầu tiên để tránh tối ưu một API nội bộ không đúng nhu cầu.

Hãy chọn điểm bắt đầu theo câu hỏi quan trọng nhất đang chưa được trả lời.

## 3. Classical TDD và London TDD: kiểm tra trạng thái hay tương tác?

Một khác biệt thường được thảo luận là cách xử lý cộng tác viên trong unit test.

### Classical hoặc state-based TDD

Cách tiếp cận classical thường ưu tiên dùng đối tượng thật khi chúng nhẹ và dễ kiểm soát. Test gọi hành vi rồi kiểm tra trạng thái hoặc kết quả có thể quan sát. Mock chỉ được dùng khi cần cô lập một phụ thuộc khó hoặc có tác động bên ngoài.

Ví dụ, một fake kho trong bộ nhớ cho phép kiểm tra số lượng còn lại sau khi giữ hàng:

~~~java
@Test
void reservationReducesAvailableStock() {
    InMemoryStockRepository repository =
        new InMemoryStockRepository(Map.of("SKU-1", 8));

    StockService service = new StockService(repository);

    service.reserve("SKU-1", 3);

    assertEquals(5, repository.available("SKU-1"));
}
~~~

Test tập trung vào trạng thái sau hành động. Nếu sau này StockService đổi cách gọi các phương thức nội bộ nhưng trạng thái vẫn đúng, test có thể không cần thay đổi.

**Điểm mạnh:** test thường ít phụ thuộc vào thứ tự gọi nội bộ và phù hợp với domain logic có trạng thái rõ ràng.

**Giới hạn:** nếu phụ thuộc có tác động bên ngoài hoặc cần xác minh một lời gọi quan trọng, chỉ kiểm tra trạng thái trong bộ nhớ có thể bỏ sót hành vi cần bảo vệ. Fake cũng có thể khác implementation thật.

### London hoặc mockist TDD

Cách tiếp cận London thường dùng mock để cô lập collaborator và xác minh thông điệp hoặc tương tác giữa các đối tượng. Nó thường kết hợp tự nhiên với outside-in: test use case trước, mô phỏng phản hồi của collaborator, rồi phát triển từng collaborator theo hợp đồng cần thiết.

Ví dụ, khi kho từ chối giữ hàng, use case không được gửi yêu cầu thanh toán:

~~~java
@Test
void doesNotChargeWhenInventoryReservationIsRejected() {
    when(inventory.reserve("SKU-1", 2)).thenReturn(false);

    PlacementResult result = service.place(
        new OrderRequest("SKU-1", 2, "customer-1", 150_000)
    );

    assertEquals(PlacementResult.REJECTED, result);
    verifyNoInteractions(paymentGateway);
}
~~~

Ở đây, “không gửi thanh toán khi kho từ chối” là một tương tác có ý nghĩa đối với ranh giới thanh toán. Mock giúp xác minh rõ hành vi đó.

**Điểm mạnh:** dễ làm rõ giao thức giữa các collaborator, thứ tự nghiệp vụ quan trọng và cách một use case phối hợp phụ thuộc.

**Giới hạn:** nếu verify quá nhiều lời gọi, test sẽ gắn chặt với cách triển khai. Một refactor thay đổi cách phối hợp nội bộ có thể làm test đỏ dù hành vi công khai không đổi.

### Chọn theo điều cần chứng minh

| Câu hỏi của test | Hướng thường phù hợp |
|---|---|
| Sau thao tác, trạng thái domain có đúng không? | Đối tượng thật hoặc fake, kiểm tra trạng thái |
| Một dịch vụ bên ngoài phải được gọi với dữ liệu nào? | Mock hoặc recording fake |
| Một collaborator trả về kết quả nào để kiểm tra nhánh? | Stub hoặc Mockito stubbing |
| Nhiều đối tượng phối hợp có tạo ra kết quả cuối đúng không? | Test ở mức component/use case, có thể kết hợp state và interaction |
| Cấu trúc nội bộ có thể đổi thường xuyên không? | Ưu tiên assertion trên kết quả và hợp đồng ổn định |

Classical không có nghĩa là cấm mock; London không có nghĩa là mock mọi đối tượng. Hai cách là những khuynh hướng thiết kế test, không phải luật cấm hoặc bắt buộc.

## 4. ATDD và BDD bổ sung điều gì cho TDD?

TDD thường được thực hành ở cấp lập trình viên hoặc nhóm phát triển để dẫn dắt thiết kế mã. Khi yêu cầu nghiệp vụ còn mơ hồ, nhóm có thể cần một cách làm rõ ví dụ và tiêu chí chấp nhận trước khi đi vào unit test.

### Acceptance Test-Driven Development (ATDD)

ATDD tập trung vào việc nhóm thống nhất tiêu chí chấp nhận trước khi triển khai. Product owner, chuyên gia nghiệp vụ, kiểm thử viên và lập trình viên cùng làm rõ các ví dụ cho thấy khi nào một tính năng được xem là hoàn thành.

Ví dụ, với miễn phí vận chuyển, nhóm thống nhất:

- Đơn hàng 499.999 đồng phải trả 30.000 đồng.
- Đơn hàng 500.000 đồng được miễn phí.
- Đơn hàng 500.001 đồng được miễn phí.

Những ví dụ này có thể trở thành acceptance test tự động hoặc tiêu chí kiểm thử thủ công. Sau đó, lập trình viên dùng TDD ở cấp unit để xây dựng logic đáp ứng các ví dụ.

### Behavior-Driven Development (BDD)

BDD nhấn mạnh việc mô tả hành vi bằng ngôn ngữ chung mà người nghiệp vụ và kỹ thuật cùng hiểu. Given–When–Then là một cách trình bày kịch bản:

~~~gherkin
Feature: Miễn phí vận chuyển

  Scenario: Đơn hàng đạt ngưỡng miễn phí
    Given tổng tiền hàng là 500000 đồng
    When hệ thống tính phí vận chuyển
    Then phí vận chuyển bằng 0 đồng
~~~

BDD không đơn giản là viết test bằng cú pháp Gherkin. Giá trị chính là cuộc trao đổi giúp phát hiện thuật ngữ mơ hồ, ví dụ thiếu và quy tắc biên chưa được thống nhất. Có thể dùng BDD mà không cần framework Gherkin; cũng có thể dùng Gherkin nhưng không đạt được lợi ích BDD nếu chỉ chuyển câu chữ thành test mà không có cộng tác.

ATDD, BDD và TDD có thể bổ sung nhau:

- ATDD giúp thống nhất điều kiện chấp nhận.
- BDD giúp diễn đạt hành vi bằng ngôn ngữ chung.
- TDD giúp phát triển thiết kế và implementation qua các kiểm thử nhỏ.

Không phải mọi thay đổi nội bộ đều cần một acceptance scenario. Một sửa lỗi thuật toán nhỏ đã có hợp đồng rõ có thể chỉ cần unit test. Một quy trình nghiệp vụ liên phòng ban thường hưởng lợi nhiều hơn từ việc thống nhất ví dụ chấp nhận trước.

## 5. Ví dụ kết hợp phong cách: giữ hàng và thanh toán

Giả sử yêu cầu là: khách hàng chỉ được thanh toán sau khi kho giữ đủ số lượng. Khi kho từ chối, đơn hàng bị từ chối và cổng thanh toán không được gọi.

Nhóm có thể làm theo một chuỗi linh hoạt:

1. Cùng người nghiệp vụ thống nhất acceptance example: tồn kho 8, yêu cầu 3 thì giữ thành công; yêu cầu 9 thì bị từ chối.
2. Viết acceptance test hoặc test use case cho hành vi checkout từ góc nhìn bên gọi.
3. Dùng outside-in để xác định CheckoutService cần gọi cổng kho và cổng thanh toán.
4. Dùng mock hoặc recording fake để xác minh cổng thanh toán không được gọi khi kho từ chối.
5. Dùng inside-out để viết unit test cho quy tắc Stock không cho phép giữ vượt tồn kho.
6. Dùng fake repository để kiểm tra trạng thái trong bộ nhớ và integration test để xác minh cập nhật nguyên tử với cơ sở dữ liệu.
7. Refactor các lớp khi các test liên quan vẫn đạt.

Sơ đồ minh họa:

~~~mermaid
flowchart TD
    A["Thống nhất ví dụ chấp nhận (ATDD/BDD)"] --> B["Test use case từ bên ngoài"]
    B --> C["Xác định ranh giới và collaborator"]
    C --> D["Mock hoặc recording fake ở ranh giới"]
    D --> E["Test quy tắc domain từ bên trong"]
    E --> F["Dùng đối tượng thật hoặc fake cho trạng thái"]
    F --> G["Integration test cho giao dịch thật"]
    G --> H["Refactor khi các hành vi vẫn được bảo vệ"]
~~~

Đây không phải trình tự bắt buộc cho mọi tính năng. Nếu nhóm đã hiểu rõ quy tắc tồn kho, có thể bắt đầu từ unit test domain trước. Nếu rủi ro chính nằm ở việc thanh toán bị gọi sai thời điểm, test use case và tương tác có thể được ưu tiên trước.

## 6. Các yếu tố quyết định nên chọn phong cách nào

Đừng chọn phong cách chỉ vì nhóm đang quen một framework hoặc vì một bài viết nói rằng một cách là “đúng”. Hãy đánh giá một số yếu tố cụ thể.

### Mức độ rõ ràng của quy tắc

- Nếu quy tắc nhỏ, rõ và độc lập, inside-out với state-based test thường tạo phản hồi nhanh.
- Nếu yêu cầu mơ hồ ở cấp luồng người dùng, acceptance example hoặc outside-in có thể giúp làm rõ trước.
- Nếu chưa biết các thành phần cần phối hợp ra sao, một test use case nhỏ có thể giúp khám phá ranh giới.

### Số lượng và tính chất phụ thuộc

- Ít phụ thuộc, đối tượng thuần logic: ưu tiên đối tượng thật và test trạng thái.
- Phụ thuộc bên ngoài khó kiểm soát: dùng stub/fake để cô lập.
- Tương tác bên ngoài là cam kết: mock hoặc recording fake để xác minh.
- Tích hợp phức tạp hoặc rủi ro cao: bổ sung integration/contract test.

### Mức độ ổn định của kiến trúc

- Khi ranh giới chưa ổn định, tránh mock mọi lớp nội bộ vì test có thể khóa sớm cấu trúc chưa chín.
- Khi API hoặc port đã là hợp đồng ổn định, kiểm tra tương tác qua ranh giới có thể hữu ích.
- Khi domain model chưa rõ, một số test nhỏ có thể giúp khám phá mô hình trước khi chốt nhiều abstraction.

### Tốc độ phản hồi cần thiết

- Unit test thường phù hợp cho vòng Red–Green ngắn.
- Component hoặc integration test phù hợp để xác minh tương tác giữa các phần.
- Acceptance test thường rộng hơn và có thể chậm hơn, nên chọn số lượng vừa đủ cho các luồng có giá trị cao.

Tốc độ không phải lý do để bỏ qua một rủi ro quan trọng. Nếu một quyết định giao dịch có thể làm mất dữ liệu hoặc thu tiền sai, cần kiểm thử tích hợp phù hợp dù nó chậm hơn unit test.

### Khả năng chẩn đoán khi test đỏ

Hãy tự hỏi: nếu test thất bại, người phát triển có nhanh chóng biết sai lệch nằm ở quy tắc domain, phối hợp collaborator hay tích hợp hạ tầng không? Chọn phạm vi test sao cho kết quả có thể định vị được. Một acceptance test duy nhất không thay thế được các unit test giúp khoanh vùng logic; hàng trăm unit test cũng không chứng minh luồng xuyên hệ thống hoạt động.

### Kinh nghiệm và cách phối hợp của nhóm

Một nhóm mới với TDD có thể bắt đầu bằng test đơn vị đơn giản và quy ước rõ ràng. Khi nhóm đã quen, có thể bổ sung outside-in, mockist hoặc ATDD cho các vấn đề phù hợp. Pair programming hoặc mob programming có thể giúp trao đổi nhanh khi lựa chọn thiết kế chưa rõ, nhưng không bắt buộc cho mọi vòng.

## 7. Ma trận gợi ý theo loại bài toán

Bảng dưới đây là điểm khởi đầu để thảo luận, không phải công thức tự động:

| Loại bài toán | Điểm bắt đầu thường hữu ích | Cách cô lập thường phù hợp | Bổ sung cần cân nhắc |
|---|---|---|---|
| Thuật toán hoặc quy tắc tính toán thuần | Inside-out | Đối tượng thật, kiểm tra kết quả | Giá trị biên, property-based test |
| Domain model có trạng thái | Inside-out | Đối tượng thật hoặc fake nhỏ | Invariant, chuỗi thao tác |
| Use case điều phối nhiều cổng | Outside-in hoặc từ use case | Stub/mock ở ranh giới | Test trạng thái và integration |
| Tích hợp dịch vụ bên thứ ba | Từ hợp đồng của adapter | Stub cho lỗi, mock/recording fake cho yêu cầu gửi đi | Contract test, sandbox integration |
| Quy trình nghiệp vụ nhiều bên | ATDD/BDD trước, rồi TDD | Acceptance test và unit test ở từng phần | Workshop ví dụ, test end-to-end chọn lọc |
| Mã cũ khó tách phụ thuộc | Từ hành vi đang quan sát được | Characterization test, fake ở seam có sẵn | Refactor từng bước, giảm phụ thuộc dần |
| Giao diện người dùng | Từ luồng người dùng hoặc component | Test component với collaborator kiểm soát | Acceptance/E2E cho hành trình quan trọng |

Ví dụ, thuật toán tính thuế không cần mock một lớp cho từng phép tính. Ngược lại, một dịch vụ điều phối gửi email và thanh toán có thể cần xác minh rằng thông điệp được gửi đúng một lần khi giao dịch được xác nhận. Phong cách phù hợp phụ thuộc vào điều test cần chứng minh, không phụ thuộc vào nhãn của dự án.

## 8. Dấu hiệu nhóm đang áp dụng phong cách quá cứng nhắc

Một phong cách hữu ích sẽ trở thành gánh nặng khi nhóm tuân theo nó dù bối cảnh đã thay đổi. Một số dấu hiệu:

**Mock mọi collaborator.** Test phải cấu hình nhiều mock cho các đối tượng thuần dữ liệu hoặc logic đơn giản. Thay đổi cấu trúc nội bộ làm nhiều test đỏ dù hành vi vẫn đúng. Hãy dùng đối tượng thật khi có thể và mock tại ranh giới có ý nghĩa.

**Cấm mock trong mọi trường hợp.** Test vô tình gọi mạng, ghi cơ sở dữ liệu hoặc gửi thông điệp thật. Phụ thuộc bên ngoài khiến test chậm và không ổn định. Hãy cô lập những tác động không thuộc phạm vi test bằng stub, fake hoặc mock.

**Luôn bắt đầu từ acceptance test.** Một thay đổi nhỏ ở một hàm thuần phải đi qua nhiều lớp setup và test rộng trước khi nhận phản hồi. Với quy tắc đã rõ, bắt đầu từ unit test có thể hiệu quả hơn.

**Chỉ viết unit test.** Mọi lớp đều xanh nhưng giao dịch, API hoặc cấu hình thật không hoạt động. Hãy bổ sung integration, contract hoặc acceptance test cho ranh giới có rủi ro.

**Chỉ viết outside-in.** Nhóm tạo nhiều abstraction từ một luồng cấp cao trước khi hiểu domain. Hãy dừng ở một test nhỏ và phát triển quy tắc cốt lõi khi chúng cần thiết.

**Chỉ viết inside-out.** Các lớp domain được hoàn thiện nhưng không ai xác nhận use case có đáp ứng nhu cầu người dùng. Hãy dùng một test ở cấp ứng dụng hoặc acceptance khi cần kiểm tra toàn luồng.

**Đồng nhất BDD với cú pháp Gherkin.** Nhóm có nhiều file feature nhưng thiếu trao đổi để làm rõ quy tắc. Hãy tập trung vào ví dụ và ngôn ngữ chung; công cụ chỉ là phương tiện.

**Dùng một quy ước cho mọi module.** Module tính toán, module tích hợp và module giao diện có đặc điểm khác nhau. Có thể thống nhất nguyên tắc chung nhưng vẫn chọn cách thực hành riêng theo rủi ro.

## 9. Cách thay đổi phong cách mà không làm mất nhịp TDD

Nhóm không cần tổ chức một cuộc tranh luận lớn mỗi khi gặp một test mới. Có thể dùng một vòng quyết định ngắn:

1. **Nêu câu hỏi chưa được trả lời.** Ví dụ: quy tắc tồn kho có đúng không, hay dịch vụ có gọi thanh toán đúng lúc không?
2. **Chọn test nhỏ nhất trả lời câu hỏi.** Nếu là quy tắc domain, viết unit test; nếu là phối hợp, viết test use case; nếu là hợp đồng bên ngoài, viết contract hoặc integration test.
3. **Chọn cách cô lập vừa đủ.** Dùng đối tượng thật, fake, stub, mock hoặc hệ thống thật trong môi trường kiểm soát.
4. **Quan sát phản hồi.** Test có chạy nhanh, ổn định và chỉ ra đúng sai lệch không?
5. **Điều chỉnh khi có bằng chứng.** Nếu test quá dễ vỡ, giảm verify chi tiết nội bộ; nếu test bỏ sót tương tác quan trọng, thêm assertion hoặc test ở ranh giới.
6. **Giữ lại những test có giá trị ở nhiều tầng.** Unit test bảo vệ quy tắc, integration test bảo vệ tích hợp và acceptance test bảo vệ hành trình quan trọng.

Có thể ghi lại quyết định trong review hoặc ADR ngắn nếu lựa chọn ảnh hưởng đến nhiều module. Không cần ADR cho mỗi test; mục tiêu là giúp nhóm hiểu lý do khi một cách thực hành được áp dụng rộng.

## 10. Ví dụ lựa chọn trong ba tình huống

### Tình huống A: tính tổng giỏ hàng

Yêu cầu rõ: tổng tiền bằng tổng đơn giá nhân số lượng của từng dòng hàng. Không có phụ thuộc bên ngoài.

- Điểm bắt đầu: inside-out.
- Test: giỏ rỗng, một dòng, nhiều dòng, số lượng biên.
- Cách cô lập: dùng Cart và OrderLine thật.
- Lý do: quy tắc thuần và phản hồi tức thời; mock không tạo thêm giá trị.

### Tình huống B: gửi thanh toán sau khi giữ hàng

Yêu cầu có thứ tự nghiệp vụ: chỉ gửi thanh toán sau khi kho chấp nhận giữ hàng.

- Điểm bắt đầu: outside-in ở OrderService hoặc use case.
- Test: khi kho từ chối, kết quả bị từ chối và cổng thanh toán không được gọi.
- Cách cô lập: stub kho, mock hoặc recording fake cổng thanh toán.
- Bổ sung: unit test cho quy tắc giữ hàng; integration test cho giao dịch tồn kho thực.
- Lý do: câu hỏi quan trọng là sự phối hợp qua ranh giới, sau đó mới đi sâu vào từng quy tắc.

### Tình huống C: làm rõ quy trình hoàn tiền

Yêu cầu còn mơ hồ: hoàn tiền toàn phần hay một phần, xử lý khi giao dịch đã quyết toán ra sao, người dùng nhận thông báo nào.

- Điểm bắt đầu: ATDD/BDD để thống nhất ví dụ với nghiệp vụ.
- Test: acceptance examples cho các trạng thái và kết quả mong đợi.
- Cách phát triển: dùng TDD ở domain và use case, mock cổng thanh toán để mô phỏng kết quả, integration/contract test cho adapter.
- Lý do: trước khi tối ưu thiết kế mã, nhóm cần thống nhất chính xác hành vi.

Ba tình huống vẫn dùng cùng nhịp Red–Green–Refactor, nhưng điểm bắt đầu, phạm vi test và test double khác nhau.

## 11. Nguyên tắc chung để giữ tính nhất quán mà không cứng nhắc

Không áp dụng một phong cách duy nhất không có nghĩa là mỗi lập trình viên làm theo cách tùy ý. Nhóm vẫn cần những nguyên tắc chung:

- Test phải mô tả hành vi có ý nghĩa và có thể được thực thi tự động khi phù hợp.
- Expected phải độc lập với implementation.
- Red phải đến từ hành vi chưa được đáp ứng.
- Green cần là phần mã tối thiểu nhưng đúng với hợp đồng đã thống nhất.
- Refactor không được âm thầm thay đổi hành vi.
- Test double chỉ được dùng khi tạo giá trị cô lập hoặc quan sát.
- Test phải độc lập, ổn định và có thông báo đủ để chẩn đoán.
- Ranh giới rủi ro cao cần được kiểm thử ở tầng phù hợp.
- Quyết định về phong cách nên giải thích được bằng nhu cầu, không chỉ bằng sở thích.

Nhóm có thể thống nhất quy ước về tên test, cấu trúc thư mục, thư viện, cách chạy test và tiêu chí review. Những quy ước đó giúp làm việc nhất quán mà không buộc mọi bài toán dùng cùng một chiến thuật.

## 12. Checklist chọn phong cách cho một bài toán cụ thể

Trước khi bắt đầu vòng TDD, hãy tự hỏi:

1. Hành vi cần xây dựng đã rõ ở cấp domain, use case hay acceptance chưa?
2. Câu hỏi quan trọng nhất hiện tại là quy tắc nội bộ, sự phối hợp hay tích hợp bên ngoài?
3. Có thể bắt đầu bằng một test nhỏ ở cấp nào để nhận phản hồi nhanh và dễ định vị lỗi?
4. Phụ thuộc nào có thể dùng thật an toàn, phụ thuộc nào cần stub/fake/mock?
5. Test cần xác minh trạng thái cuối hay một tương tác thực sự thuộc hợp đồng?
6. Ranh giới đang mock có ổn định hay chỉ là cấu trúc nội bộ có thể đổi?
7. Có yêu cầu nghiệp vụ mơ hồ cần ATDD/BDD làm rõ bằng ví dụ không?
8. Có rủi ro về giao dịch, dữ liệu, bảo mật hoặc tích hợp cần test ở tầng rộng hơn không?
9. Nếu test đỏ, nhóm có thể xác định nguyên nhân nhanh không?
10. Khi bối cảnh thay đổi, nhóm có sẵn sàng đổi cách tiếp cận mà vẫn giữ Red–Green–Refactor không?

Không có phong cách TDD nào tối ưu cho mọi bài toán. Inside-out có thể làm rõ domain, outside-in có thể dẫn dắt luồng sử dụng, state-based test có thể bảo vệ trạng thái, mockist test có thể xác minh tương tác, còn ATDD/BDD giúp nhóm thống nhất hành vi trước khi triển khai. Hãy chọn theo câu hỏi cần trả lời và mức rủi ro đang xử lý; kết hợp các cách khi chúng bổ sung cho nhau, rồi điều chỉnh dựa trên chất lượng phản hồi thực tế. Điều cần giữ nhất quán là test phải dẫn dắt hành vi và thiết kế qua Red–Green–Refactor, còn phong cách là công cụ phục vụ mục tiêu đó.

