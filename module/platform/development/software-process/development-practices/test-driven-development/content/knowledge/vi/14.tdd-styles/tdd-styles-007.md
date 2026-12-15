# Chọn phong cách theo độ phức tạp, phụ thuộc và nhu cầu phản hồi

Trong chương **Phong cách TDD** của module **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT**, Test-Driven Development (TDD) có thể được thực hành theo nhiều cách. Có nhóm bắt đầu từ mô hình miền và kiểm thử đơn vị nhỏ, có nhóm bắt đầu từ hành vi ở ranh giới hệ thống rồi lần lượt đi sâu vào các thành phần. Có nhóm ưu tiên đối tượng thật và xác nhận trạng thái cuối, có nhóm dùng mock để kiểm tra tương tác giữa các thành phần.

Không có một phong cách phù hợp với mọi tình huống. Việc lựa chọn phụ thuộc vào độ phức tạp của quy tắc nghiệp vụ, số lượng và tính chất của phụ thuộc, rủi ro tích hợp, cùng tốc độ phản hồi mà nhóm cần. Điều quan trọng là giữ được nhịp Red–Green–Refactor: mỗi kiểm thử phải mô tả một hành vi rõ ràng, tạo phản hồi có ý nghĩa, rồi dẫn dắt thay đổi nhỏ tiếp theo.

## Hai hướng bắt đầu phổ biến: inside-out và outside-in

Hai hướng này mô tả điểm xuất phát của quá trình phát triển. Chúng không phải hai quy trình cứng nhắc; trong một tính năng, nhóm có thể chuyển hướng khi hiểu rõ hơn về miền nghiệp vụ hoặc ranh giới tích hợp.

### Inside-out: bắt đầu từ lõi nghiệp vụ

Inside-out bắt đầu với quy tắc nhỏ, mô hình miền hoặc một đối tượng có trách nhiệm rõ ràng. Người phát triển viết kiểm thử cho logic cốt lõi, triển khai để đạt Green, rồi mở rộng dần sang các dịch vụ điều phối và giao tiếp bên ngoài.

Hướng này phù hợp khi:

- Quy tắc nghiệp vụ là phần phức tạp nhất và cần được khám phá kỹ.
- Có thể kiểm tra logic bằng dữ liệu trong bộ nhớ mà không cần hạ tầng ngoài.
- Mô hình miền hoặc các invariant chưa rõ và cần được làm sáng tỏ qua ví dụ.
- Nhóm muốn nhận phản hồi rất nhanh ở cấp độ hàm, đối tượng hoặc value object.

Ví dụ, với chức năng tính giá đơn hàng, có thể bắt đầu từ Money, DiscountPolicy và ShippingFeeCalculator. Các lớp này được chạy thật trong kiểm thử vì chúng là chính logic cần xác nhận. Sau khi các quy tắc tính toán ổn định, nhóm xây dựng CheckoutService để phối hợp chúng, rồi kiểm tra cổng thanh toán hoặc kho đơn hàng ở các ranh giới.

Điểm mạnh của inside-out là các quy tắc cốt lõi được xác nhận sớm và độc lập. Rủi ro là nhóm có thể thiết kế nhiều lớp nội bộ trước khi hiểu đầy đủ hành vi mà người dùng cần. Hãy thường xuyên đối chiếu mô hình với một luồng nghiệp vụ hoàn chỉnh để tránh xây dựng cấu trúc không phục vụ yêu cầu.

### Outside-in: bắt đầu từ hành vi ở ranh giới

Outside-in bắt đầu từ một hành vi mà caller hoặc người dùng quan sát được. Kiểm thử đầu tiên có thể gọi API, controller hoặc một use case ở ranh giới ứng dụng. Khi kiểm thử cho thấy thành phần cần một cộng tác viên chưa có, nhóm tiếp tục đi vào bên trong, tạo các kiểm thử nhỏ hơn cho từng trách nhiệm.

Hướng này phù hợp khi:

- Yêu cầu được diễn đạt tốt nhất bằng luồng người dùng hoặc hợp đồng API.
- Tính năng phụ thuộc vào nhiều thành phần phối hợp.
- Rủi ro chính nằm ở điều phối, thứ tự gọi hoặc tác dụng phụ.
- Nhóm cần xác nhận sớm rằng một luồng có ý nghĩa đi xuyên qua các tầng.

Ví dụ, với chức năng thanh toán đơn hàng, có thể bắt đầu từ hành vi “khi khách xác nhận thanh toán, hệ thống tính tổng tiền, yêu cầu cổng thanh toán thu đúng số tiền và chỉ đánh dấu đơn hàng đã thanh toán khi giao dịch được chấp thuận”. Kiểm thử ở cấp use case có thể dùng fake hoặc mock cho gateway để kiểm soát phản hồi. Khi phần điều phối được làm rõ, nhóm viết kiểm thử riêng cho quy tắc tính giá và chuyển trạng thái.

Outside-in giúp giữ thiết kế hướng đến hành vi cần cung cấp và phát hiện sớm thiếu sót trong kết nối các thành phần. Rủi ro là nếu kiểm thử đầu tiên quá lớn, lỗi có thể khó định vị và vòng phản hồi chậm. Hãy chia luồng thành các hành vi nhỏ và bổ sung kiểm thử đơn vị cho quy tắc nội bộ.

## Hai cách xác nhận cộng tác: state-based và interaction-based

Một trục lựa chọn khác là cách kiểm thử xác nhận đối tượng đang xét đã làm đúng việc.

### State-based testing và phong cách classicist

State-based testing kiểm tra trạng thái hoặc kết quả quan sát được sau khi hành động hoàn tất. Phong cách classicist thường ưu tiên đối tượng thật, cộng tác viên thật trong bộ nhớ và assertion trên kết quả. Cách tiếp cận này thường được gọi là Chicago school trong một số tài liệu TDD.

Ví dụ, sau khi thêm sản phẩm vào giỏ hàng, kiểm thử xác nhận số dòng hàng và tổng tiền:

~~~java
@Test
void addingProductUpdatesCartState() {
    ShoppingCart cart = new ShoppingCart();

    cart.add(new Product("P-1", "Notebook", 50_000), 2);

    assertEquals(1, cart.items().size());
    assertEquals(100_000, cart.total());
}
~~~

Kiểm thử này dùng ShoppingCart thật và kiểm tra trạng thái sau hành động. Nó xác nhận kết quả mà caller quan tâm mà không buộc cấu trúc nội bộ phải giữ nguyên.

State-based phù hợp khi trạng thái cuối thể hiện đầy đủ hợp đồng. Nó cũng thuận tiện khi cộng tác viên nhẹ, xác định và có thể khởi tạo nhanh. Nếu đối tượng thật truy cập mạng, cơ sở dữ liệu hoặc hệ thống khó kiểm soát, không nên đưa tác dụng phụ đó vào một kiểm thử đơn vị chỉ để giữ phong cách classicist; hãy cô lập ranh giới thích hợp.

### Interaction-based testing và phong cách mockist

Interaction-based testing xác nhận một tương tác có ý nghĩa đã xảy ra, chẳng hạn gửi đúng số tiền đến cổng thanh toán hoặc phát một thông điệp sau khi đơn hàng được tạo. Phong cách mockist thường dùng mock để kiểm tra các lời gọi giữa các đối tượng; cách tiếp cận này thường được gọi là London school.

Ví dụ, CheckoutService phải gửi số tiền sau giảm giá đến PaymentGateway:

~~~java
@Test
void sendsDiscountedAmountToPaymentGateway() {
    DiscountPolicy policy = new DiscountPolicy();
    RecordingPaymentGateway gateway = new RecordingPaymentGateway();
    CheckoutService service = new CheckoutService(policy, gateway);

    service.checkout(200_000);

    assertEquals(180_000, gateway.chargedAmount());
    assertTrue(gateway.wasCalled());
}
~~~

Ở đây RecordingPaymentGateway là fake có ghi nhận tương tác. Với thư viện mock, có thể xác minh phương thức charge được gọi với số tiền 180.000 đồng. Tương tác đó có ý nghĩa vì việc gửi yêu cầu thanh toán là một phần của hợp đồng use case.

Interaction-based phù hợp khi hành vi quan trọng là một tác dụng phụ hoặc thứ tự phối hợp mà trạng thái cuối không thể chứng minh. Rủi ro là kiểm thử có thể gắn chặt với chi tiết triển khai. Nếu xác minh mọi lời gọi nội bộ, một lần refactor có thể làm test thất bại dù người dùng không nhận thấy thay đổi.

Không phải mọi tương tác đều đáng xác minh. Hãy hỏi liệu caller hoặc hệ thống bên ngoài có phụ thuộc vào tương tác đó hay không. Nếu không, assertion trên kết quả thường bền vững hơn.

## Các trục lựa chọn độc lập, không phải một cặp đối lập

Inside-out thường đi cùng state-based và outside-in thường đi cùng interaction-based, nhưng đây chỉ là những kết hợp hay gặp. Hai quyết định trả lời hai câu hỏi khác nhau:

- **Điểm xuất phát:** bắt đầu từ lõi nghiệp vụ hay từ hành vi ở ranh giới?
- **Cách xác nhận:** kiểm tra trạng thái/kết quả hay kiểm tra tương tác có ý nghĩa?

Có thể bắt đầu outside-in nhưng vẫn dùng đối tượng thật cho các thành phần đơn giản và xác nhận trạng thái cuối. Cũng có thể phát triển inside-out nhưng dùng spy hoặc fake để kiểm tra một sự kiện quan trọng mà quy tắc miền phải phát ra.

| Tình huống | Điểm bắt đầu có thể phù hợp | Cách xác nhận thường hữu ích |
|---|---|---|
| Hàm tính thuế thuần | Inside-out | State-based với đầu vào và kết quả |
| Mô hình giỏ hàng trong bộ nhớ | Inside-out | State-based trên giỏ hàng |
| Use case thanh toán nhiều gateway | Outside-in | Interaction-based ở ranh giới thanh toán và state-based cho trạng thái đơn |
| API tạo tài khoản | Outside-in | Kiểm tra response, trạng thái lưu và thông điệp phát ra |
| Quy tắc chuyển trạng thái đơn hàng phức tạp | Inside-out để khám phá invariant, sau đó kiểm tra luồng ngoài | State-based và một số tương tác nghiệp vụ |
| Tích hợp với dịch vụ bên thứ ba | Outside-in ở hợp đồng tích hợp | Fake/mock trong unit test, kiểm thử tích hợp ở môi trường thử nghiệm |

Không nên chọn phong cách chỉ vì nhóm đã quen với một thư viện mock hoặc một cấu trúc test. Hãy chọn theo loại rủi ro và bằng chứng cần thu được.

## Chọn phong cách theo độ phức tạp của nghiệp vụ

Độ phức tạp nghiệp vụ và độ phức tạp kỹ thuật không giống nhau. Một phép tính có thể không phụ thuộc hệ thống ngoài nhưng có nhiều quy tắc, giới hạn và ngoại lệ. Ngược lại, một quy tắc đơn giản có thể được triển khai qua nhiều dịch vụ bên ngoài.

### Khi quy tắc miền phức tạp

Ưu tiên inside-out để khám phá mô hình và invariant. Viết các ví dụ nhỏ cho từng quy tắc, trường hợp biên và chuyển trạng thái. Dùng đối tượng miền thật và giữ test nhanh.

Ví dụ, chính sách bảo hiểm có thể có nhiều điều kiện về loại hợp đồng, thời hạn, độ tuổi và trường hợp loại trừ. Hãy xác định các phân vùng đầu vào, viết kiểm thử cho một quy tắc mỗi lần và dùng các ví dụ để làm rõ mô hình. Khi các quy tắc riêng đã rõ, thêm kiểm thử use case để xác nhận chúng được phối hợp đúng.

### Khi điều phối là phần phức tạp

Ưu tiên outside-in để làm rõ trình tự và hợp đồng giữa các thành phần. Xác định điều kiện nào phải được kiểm tra trước, thành phần nào được gọi và điều gì xảy ra nếu một bước thất bại.

Ví dụ, quy trình đặt hàng có thể giữ tồn kho, thu tiền, ghi đơn hàng và gửi xác nhận. Một kiểm thử ở cấp use case giúp làm rõ luồng thành công và các nhánh lỗi. Dùng test double tại các ranh giới có tác dụng phụ để kiểm soát phản hồi và tránh thực hiện giao dịch thật.

### Khi cả nghiệp vụ và tích hợp đều phức tạp

Kết hợp hai hướng theo lát cắt nhỏ. Bắt đầu từ một hành vi người dùng có giá trị, xác định phần quy tắc miền cần thiết, rồi kiểm tra quy tắc đó độc lập. Quay lại use case để nối các thành phần. Tránh xây dựng toàn bộ mô hình miền hoặc toàn bộ hạ tầng tích hợp trước khi có một hành vi hoàn chỉnh được xác nhận.

## Chọn theo loại phụ thuộc và nhu cầu phản hồi

Các phụ thuộc ảnh hưởng đến tốc độ, tính ổn định và phạm vi kiểm thử.

| Phụ thuộc | Cách xử lý thường phù hợp | Lý do |
|---|---|---|
| Value object, calculator thuần | Dùng thật | Nhanh, xác định và là logic cần kiểm tra |
| Collection trong bộ nhớ | Dùng thật, tạo mới cho từng ca | Không cần mô phỏng cấu trúc chuẩn |
| Clock | Tiêm Clock và dùng Clock.fixed | Kiểm soát thời điểm mà không cần mock mọi lời gọi |
| Repository có adapter database | Fake cho unit test; database thử nghiệm cho integration test | Tách logic dịch vụ khỏi I/O |
| Payment gateway hoặc API ngoài | Fake/mock/stub trong unit test | Không tạo giao dịch thật, mô phỏng được lỗi |
| Hàng đợi hoặc event broker | Fake cho logic điều phối; broker thử nghiệm cho integration test | Kiểm tra cả hợp đồng và kết nối ở đúng cấp độ |
| Hệ thống tệp | Thư mục tạm cho I/O thật hoặc fake nếu chỉ kiểm tra quy tắc | Cô lập dữ liệu và đường dẫn |

Phản hồi nhanh thường đến từ kiểm thử nhỏ, ít phụ thuộc và chạy trong bộ nhớ. Tuy nhiên, không nên thay thế mọi phụ thuộc nếu điều đó làm mất chính hành vi cần xác nhận. Một fake repository không chứng minh cấu hình SQL, transaction hay mapping của adapter thật hoạt động đúng. Hãy bổ sung kiểm thử tích hợp có phạm vi rõ ràng cho những rủi ro đó.

## Ví dụ kết hợp outside-in và inside-out cho thanh toán

Giả sử use case thanh toán cần:

- Tính giảm giá theo chính sách đã thống nhất.
- Gửi số tiền sau giảm đến cổng thanh toán.
- Nếu thanh toán được chấp thuận, đánh dấu đơn hàng là PAID.
- Nếu bị từ chối, đơn hàng vẫn ở trạng thái PENDING.

Có thể bắt đầu outside-in bằng kiểm thử hành vi của CheckoutService:

~~~java
@Test
void approvedPaymentMarksOrderAsPaid() {
    Order order = Order.pending(200_000);
    RecordingPaymentGateway gateway =
        RecordingPaymentGateway.approving();
    CheckoutService service =
        new CheckoutService(new DiscountPolicy(), gateway);

    service.checkout(order);

    assertEquals(OrderStatus.PAID, order.status());
    assertEquals(180_000, gateway.chargedAmount());
}
~~~

Kiểm thử này xác nhận kết quả use case và tương tác thanh toán có ý nghĩa. Gateway là fake để không gọi hệ thống thật. DiscountPolicy được dùng thật vì phép tính giảm giá là logic thuần.

Sau đó, nếu chính sách giảm giá còn nhiều nhánh, chuyển inside-out để kiểm tra riêng:

~~~java
@ParameterizedTest
@CsvSource({
    "99999, 0",
    "100000, 10000",
    "200000, 20000"
})
void calculatesDiscountAtAndAroundThreshold(
    long subtotal,
    long expectedDiscount
) {
    assertEquals(
        expectedDiscount,
        new DiscountPolicy().discountFor(subtotal)
    );
}
~~~

Tiếp tục thêm kiểm thử cho nhánh bị từ chối ở cấp use case:

~~~java
@Test
void declinedPaymentLeavesOrderPending() {
    Order order = Order.pending(200_000);
    RecordingPaymentGateway gateway =
        RecordingPaymentGateway.declining();
    CheckoutService service =
        new CheckoutService(new DiscountPolicy(), gateway);

    service.checkout(order);

    assertEquals(OrderStatus.PENDING, order.status());
}
~~~

Các lớp và factory trong ví dụ là minh họa cho hợp đồng cần kiểm tra. Trong một vòng TDD thực tế, từng kiểm thử được viết trước, chạy để thấy Red có ý nghĩa, rồi triển khai vừa đủ để đạt Green. Không cần tạo toàn bộ cấu trúc trước khi có bằng chứng từ các ca.

Ví dụ cho thấy một tính năng có thể dùng nhiều phong cách mà không mâu thuẫn: outside-in xác nhận luồng thanh toán, inside-out xác nhận phép tính giảm giá, state-based kiểm tra trạng thái đơn hàng, interaction-based kiểm tra số tiền gửi qua gateway.

## Kết hợp kiểm thử đơn vị, tích hợp và chấp nhận

Phong cách TDD cũng cần được đặt trong chiến lược kiểm thử tổng thể.

- **Kiểm thử đơn vị:** xác nhận quy tắc nhỏ và hành vi của một đối tượng hoặc nhóm đối tượng gần nhau. Nên nhanh, xác định và dễ chạy thường xuyên.
- **Kiểm thử tích hợp:** xác nhận các thành phần thật kết nối đúng, chẳng hạn repository với database thử nghiệm hoặc adapter với dịch vụ thử nghiệm.
- **Kiểm thử chấp nhận:** xác nhận một luồng nghiệp vụ đáp ứng tiêu chí người dùng hoặc sản phẩm. Có thể tự động hóa qua API, giao diện hoặc hợp đồng hệ thống.

Acceptance Test-Driven Development (ATDD) và Behavior-Driven Development (BDD) có liên hệ với TDD nhưng không đồng nghĩa với một phong cách unit TDD. ATDD thường làm rõ tiêu chí chấp nhận cùng các bên liên quan trước khi triển khai; BDD dùng ngôn ngữ ví dụ về hành vi để trao đổi và tự động hóa. Chúng có thể bổ sung cho TDD ở cấp độ khác nhau.

Không nên đặt mọi xác nhận ở một tầng duy nhất. Nếu chỉ có unit test, lỗi cấu hình tích hợp có thể lọt qua. Nếu chỉ có kiểm thử end-to-end, phản hồi thường chậm và lỗi khó định vị. Chọn số lượng và phạm vi kiểm thử theo rủi ro của hệ thống.

## Điều chỉnh phong cách khi phản hồi không còn hữu ích

Một dấu hiệu cho thấy phong cách hiện tại cần điều chỉnh là thời gian từ khi viết test đến khi hiểu nguyên nhân thất bại quá dài.

- Nếu một kiểm thử outside-in thất bại với nhiều thành phần cùng tham gia, hãy bổ sung unit test cho quy tắc bên trong để định vị lỗi nhanh hơn.
- Nếu một kiểm thử inside-out xanh nhưng use case vẫn không hoạt động, thêm kiểm thử ở ranh giới để xác nhận điều phối và tích hợp.
- Nếu mock expectation liên tục hỏng sau refactor mà hành vi không đổi, giảm kiểm tra tương tác nội bộ và chuyển sang assertion trên kết quả.
- Nếu kiểm thử dùng đối tượng thật chậm hoặc không ổn định do I/O, cô lập adapter hoặc dùng test double ở ranh giới.
- Nếu fake che giấu lỗi cấu hình của hệ thống thật, bổ sung kiểm thử tích hợp thay vì làm fake phức tạp như một bản sao của production.

Phong cách nên phục vụ phản hồi và chất lượng thiết kế. Không cần giữ một cách làm chỉ vì nhóm đã bắt đầu theo cách đó.

## Những lỗi thường gặp khi chọn phong cách

- **Xem inside-out và outside-in là hai quy trình loại trừ nhau:** một tính năng có thể chuyển hướng tùy câu hỏi cần làm rõ.
- **Đồng nhất outside-in với mockist:** outside-in vẫn có thể dùng đối tượng thật và xác nhận trạng thái.
- **Đồng nhất inside-out với việc chỉ kiểm thử lớp riêng lẻ:** các đối tượng cộng tác thật trong bộ nhớ vẫn có thể được kiểm tra cùng nhau.
- **Mock mọi phụ thuộc:** kiểm thử có thể chỉ xác nhận kịch bản do mock tạo ra.
- **Chỉ kiểm tra trạng thái cuối:** bỏ sót tương tác bên ngoài quan trọng như yêu cầu thanh toán hoặc phát thông điệp.
- **Chỉ kiểm tra tương tác:** không xác nhận kết quả nghiệp vụ mà caller nhận được.
- **Chỉ dùng một tầng kiểm thử:** bỏ sót rủi ro tích hợp hoặc làm phản hồi quá chậm.
- **Chọn phong cách theo thói quen công cụ:** không xét độ phức tạp, rủi ro và nhu cầu phản hồi của tính năng.

## Quy trình chọn phong cách cho một tính năng mới

Trước khi viết kiểm thử đầu tiên, nhóm có thể thảo luận theo trình tự:

1. **Xác định hành vi quan trọng nhất:** người dùng hoặc caller cần quan sát điều gì?
2. **Tìm phần chưa rõ nhất:** quy tắc miền, trạng thái, thứ tự điều phối hay kết nối bên ngoài?
3. **Đánh giá độ phức tạp:** phần nào có nhiều điều kiện, trường hợp biên hoặc chuyển trạng thái?
4. **Xác định phụ thuộc:** thành phần nào nhanh và xác định; thành phần nào có I/O, chi phí cao hoặc tác dụng phụ?
5. **Chọn điểm bắt đầu:** inside-out nếu cần khám phá quy tắc cốt lõi; outside-in nếu cần làm rõ luồng và hợp đồng ở ranh giới.
6. **Chọn cách xác nhận:** state-based cho kết quả và trạng thái; interaction-based cho tác dụng phụ hoặc tương tác thuộc hợp đồng.
7. **Chọn cấp độ kiểm thử:** unit test cho phản hồi nhanh, integration test cho kết nối thật, acceptance test cho tiêu chí nghiệp vụ.
8. **Lặp và đánh giá lại:** sau mỗi vòng Red–Green–Refactor, xem phản hồi có đủ nhanh và giúp định vị lỗi không.

Một quyết định tốt phải giải thích được vì sao điểm bắt đầu và cách xác nhận đó phù hợp với rủi ro đang cần xử lý. Nếu chưa rõ, bắt đầu bằng một ca nhỏ có thể chạy nhanh, rồi điều chỉnh khi xuất hiện bằng chứng mới.

## Danh sách rà soát

- Hành vi được kiểm tra có liên hệ rõ với yêu cầu hoặc hợp đồng không?
- Quy tắc nghiệp vụ phức tạp nhất đã có các ví dụ độc lập chưa?
- Ranh giới tích hợp quan trọng đã được kiểm tra ở cấp độ phù hợp chưa?
- Đối tượng thật có thể dùng mà vẫn giữ test nhanh và xác định không?
- Test double chỉ thay thế những phụ thuộc khó kiểm soát hoặc có tác dụng phụ cần cô lập?
- Assertion xác nhận cả kết quả và những tương tác thực sự thuộc hợp đồng?
- Kiểm thử đủ nhỏ để hiểu nguyên nhân khi thất bại?
- Có thể chạy các kiểm thử thường xuyên mà không phụ thuộc thứ tự?
- Có chiến lược bổ sung kiểm thử tích hợp và chấp nhận cho rủi ro còn lại?
- Nhóm sẵn sàng đổi phong cách khi phản hồi hiện tại chậm hoặc thiếu bằng chứng?

Chọn phong cách TDD là chọn cách nhận bằng chứng phù hợp cho vấn đề đang giải quyết. Inside-out hữu ích khi cần làm rõ quy tắc và mô hình miền; outside-in hữu ích khi cần làm rõ luồng và hợp đồng ở ranh giới. State-based và interaction-based là hai cách xác nhận có thể phối hợp tùy hành vi. Khi cân nhắc độ phức tạp, phụ thuộc và nhu cầu phản hồi, nhóm có thể kết hợp các cách tiếp cận để giữ vòng Red–Green–Refactor ngắn, rõ và có giá trị.
