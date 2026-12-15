# Thiết kế thông báo thất bại giúp xác định nguyên nhân

Trong Test-Driven Development (TDD), một kiểm thử không chỉ cho biết hành vi có đúng hay không. Khi thất bại, nó còn cần giúp lập trình viên hiểu **điều gì đã sai, trong bối cảnh nào và kết quả thực tế khác mong đợi ra sao**. Một thông báo thất bại tốt rút ngắn thời gian chẩn đoán, giúp tìm đúng phần mã cần xem và làm cho bộ kiểm thử trở thành tài liệu hữu ích khi bảo trì.

Thông báo mặc định của assertion thường đã có expected và actual. Tuy nhiên, với quy tắc nghiệp vụ phức tạp, dữ liệu nhiều trường hoặc nhiều trường hợp biên, chỉ hai giá trị có thể chưa đủ. Cần thiết kế assertion, tên test và thông tin ngữ cảnh để khi test đỏ, người đọc có thể lần theo nguyên nhân mà không phải chạy lại nhiều lần hoặc đặt breakpoint một cách mò mẫm.

Bài này trình bày cách tạo thông báo thất bại rõ ràng với JUnit, cách lựa chọn thông tin cần hiển thị, cách tránh thông báo gây nhiễu và cách dùng lỗi test để hỗ trợ chu trình Red–Green–Refactor.

## 1. Một thông báo thất bại tốt cần cho biết điều gì?

Khi một test thất bại, người đọc cần nhận diện nhanh bốn điểm:

1. **Hành vi đang được kiểm tra:** test nào và quy tắc nào không còn đúng?
2. **Bối cảnh liên quan:** dữ liệu đầu vào, trạng thái hoặc điều kiện nào dẫn đến kết quả đó?
3. **Kết quả mong đợi và thực tế:** giá trị nào được yêu cầu, giá trị nào được trả về?
4. **Vị trí cần điều tra:** assertion hoặc bước hành động nào phát hiện sai lệch?

Ví dụ, thông báo mặc định:

~~~text
expected: <0> but was: <30000>
~~~

Thông báo này cho biết hai giá trị khác nhau nhưng chưa giải thích vì sao 0 là kết quả mong đợi. Nếu test kiểm tra miễn phí vận chuyển khi đơn hàng đạt ngưỡng, ngữ cảnh hữu ích hơn sẽ là:

~~~text
Phí vận chuyển phải bằng 0 khi tổng tiền đạt ngưỡng miễn phí.
expected: <0> but was: <30000>
~~~

Thông báo thứ hai giúp người đọc liên hệ lỗi với quy tắc nghiệp vụ. Tên test tốt cũng góp phần cung cấp bối cảnh, vì vậy không nên cố nhồi mọi thông tin vào message nếu tên test và dữ liệu đã thể hiện rõ.

Một thông báo tốt thường ngắn, cụ thể, có thể hành động và không lặp lại những gì báo cáo đã hiển thị. Mục tiêu là giảm thời gian tìm nguyên nhân, không phải tạo một đoạn văn dài cho mọi assertion.

## 2. Bắt đầu bằng tên test có ý nghĩa

Trước khi thêm message tùy chỉnh, hãy đặt tên test mô tả hành vi. Tên test thường xuất hiện trong báo cáo và stack trace, giúp định vị lỗi ngay cả khi assertion chỉ dùng thông báo mặc định.

Tên khó hiểu:

~~~java
@Test
void test3() {
    // ...
}
~~~

Tên hướng hành vi:

~~~java
@Test
void shippingIsFreeWhenOrderReachesThreshold() {
    // ...
}
~~~

Khi test thất bại, tên thứ hai cho biết quy tắc nào đang được kiểm tra. Nếu báo cáo còn hiển thị tên lớp, người đọc có thể xác định ngay khu vực nghiệp vụ liên quan.

Có thể dùng @DisplayName để hiển thị câu dễ đọc hơn:

~~~java
@DisplayName("Miễn phí vận chuyển khi đơn hàng đạt ngưỡng")
@Test
void shippingIsFreeWhenOrderReachesThreshold() {
    // ...
}
~~~

Tên test và display name nên bổ sung cho nhau. Không cần lặp toàn bộ điều kiện trong cả tên phương thức, display name và message assertion. Chọn một nơi thể hiện bối cảnh chính, nơi khác bổ sung thông tin còn thiếu.

## 3. Dùng assertion để hiển thị expected và actual

JUnit Jupiter cung cấp các assertion phổ biến như assertEquals, assertTrue, assertFalse, assertNull, assertNotNull, assertThrows và assertIterableEquals. Hãy chọn assertion thể hiện trực tiếp điều kiện cần xác minh.

Ví dụ:

~~~java
@Test
void totalEqualsSumOfItemAmounts() {
    Cart cart = new Cart();
    cart.addItem(new BigDecimal("120000"), 2);
    cart.addItem(new BigDecimal("80000"), 1);

    assertEquals(
        new BigDecimal("320000"),
        cart.total(),
        "Tổng tiền phải bằng tổng giá trị các mặt hàng"
    );
}
~~~

Với assertEquals, truyền expected trước, actual sau. Khi thất bại, JUnit có thể hiển thị cả hai giá trị. Message tùy chỉnh giải thích ý nghĩa của phép so sánh.

Đừng đảo thứ tự expected và actual. Nếu truyền ngược, báo cáo có thể làm người đọc hiểu nhầm kết quả nào là yêu cầu và kết quả nào đến từ chương trình.

Một số ví dụ khác:

~~~java
assertTrue(
    order.isConfirmed(),
    "Đơn hàng phải được xác nhận sau khi thanh toán được chấp nhận"
);

assertFalse(
    stock.reserve(9),
    "Yêu cầu giữ vượt số lượng khả dụng phải bị từ chối"
);

assertNotNull(
    order.confirmationCode(),
    "Đơn hàng đã xác nhận phải có mã xác nhận"
);
~~~

Nếu tên test đã diễn đạt chính xác hành vi và expected/actual đủ rõ, có thể không cần message riêng. Thông báo mặc định ngắn thường hữu ích hơn một message dài lặp lại tên test.

## 4. Đưa ngữ cảnh vào message khi dữ liệu có nhiều trường

Khi test chạy với nhiều bộ dữ liệu, message nên chỉ ra trường hợp cụ thể đang thất bại. Ví dụ, cùng một quy tắc phí vận chuyển được kiểm tra ở nhiều mức tổng tiền.

~~~java
@ParameterizedTest
@CsvSource({
    "499999, 30000",
    "500000, 0",
    "700000, 0"
})
void shippingFeeFollowsOrderThreshold(
    long subtotal,
    long expectedFee
) {
    ShippingPolicy policy = new ShippingPolicy();

    long actualFee = policy.shippingFee(subtotal);

    assertEquals(
        expectedFee,
        actualFee,
        () -> "Sai phí giao hàng với tổng tiền " + subtotal + " đồng"
    );
}
~~~

Khi một trường hợp thất bại, message giúp biết giá trị đầu vào nào gây ra lỗi. Với parameterized test, cũng có thể đặt tên từng lần chạy bằng thuộc tính name của @ParameterizedTest để dữ liệu xuất hiện trong báo cáo:

~~~java
@ParameterizedTest(
    name = "tổng tiền {0} đồng, phí giao hàng mong đợi {1} đồng"
)
~~~

Có thể kết hợp tên lần chạy và message assertion, nhưng hãy tránh hiển thị cùng một thông tin hai lần nếu báo cáo đã đủ rõ.

## 5. Dùng message dạng Supplier khi cần tạo có điều kiện

JUnit Jupiter cho phép truyền Supplier<String> vào nhiều assertion có hỗ trợ message supplier. Ví dụ:

~~~java
assertEquals(
    expectedFee,
    actualFee,
    () -> "Sai phí giao hàng cho đơn hàng " + orderId
);
~~~

Supplier chỉ được gọi khi assertion thất bại, vì vậy phù hợp khi việc tạo message tốn chi phí hoặc cần định dạng dữ liệu. Với chuỗi ngắn, message trực tiếp thường dễ đọc hơn.

Không nên xây một hệ thống định dạng phức tạp cho mọi assertion. Chỉ dùng supplier khi có lợi ích rõ ràng về hiệu năng hoặc cách lấy thông tin. Nội dung message vẫn cần ngắn và tập trung vào ngữ cảnh liên quan.

## 6. Kiểm tra nhiều điều kiện bằng assertAll

Một hành vi có thể tạo ra nhiều hậu điều kiện liên quan. Ví dụ, giữ hàng thành công phải trả về kết quả chấp nhận, giảm tồn kho và ghi nhận lượt giữ. Nếu dùng nhiều assertion độc lập, test sẽ dừng ở assertion đầu tiên thất bại.

JUnit Jupiter có assertAll để thực hiện tất cả các assertion trong nhóm và báo cáo những assertion thất bại:

~~~java
@Test
void reservationUpdatesStockAndRecordsReservation() {
    Stock stock = new Stock(8);

    boolean accepted = stock.reserve(3);

    assertAll(
        "Giữ hàng thành công",
        () -> assertTrue(
            accepted,
            "Yêu cầu giữ hàng phải được chấp nhận"
        ),
        () -> assertEquals(
            5,
            stock.available(),
            "Số lượng khả dụng phải giảm từ 8 xuống 5"
        ),
        () -> assertEquals(
            List.of(3),
            stock.reservations(),
            "Hệ thống phải ghi nhận lượt giữ 3 đơn vị"
        )
    );
}
~~~

Khi nhiều hậu điều kiện cùng thuộc một hành vi, assertAll giúp nhìn thấy toàn bộ sai lệch trong một lần chạy. Điều này đặc biệt hữu ích khi kiểm tra trạng thái đối tượng hoặc kết quả của một thao tác nhiều bước.

Không gom các assertion không liên quan vào một assertAll lớn. Nếu các điều kiện thuộc những hành vi độc lập, hãy tách test để mỗi test có một mục đích rõ ràng. Ngoài ra, các biểu thức bên trong assertAll nên là assertion độc lập; nếu một bước chuẩn bị dữ liệu bị lỗi trước đó, cần xử lý lỗi ở phần Arrange/Act thay vì trông chờ assertAll tiếp tục.

## 7. Thiết kế thông báo cho ngoại lệ

Khi hợp đồng quy định một đầu vào không hợp lệ phải phát sinh ngoại lệ, dùng assertThrows để kiểm tra loại ngoại lệ. Có thể tiếp tục kiểm tra message hoặc thuộc tính của ngoại lệ nếu nội dung đó là một phần của hợp đồng.

~~~java
@Test
void rejectsNonPositiveReservationQuantity() {
    Stock stock = new Stock(8);

    IllegalArgumentException exception = assertThrows(
        IllegalArgumentException.class,
        () -> stock.reserve(0),
        "Số lượng giữ bằng 0 phải bị từ chối"
    );

    assertEquals(
        "Reservation quantity must be positive",
        exception.getMessage(),
        "Thông báo lỗi phải giải thích quy tắc số lượng"
    );
}
~~~

Chỉ kiểm tra nội dung message ngoại lệ khi người dùng hoặc thành phần gọi có lý do dựa vào nó, hoặc khi message là một phần yêu cầu đã thống nhất. Nếu nội dung chỉ là chi tiết triển khai, kiểm tra quá chính xác có thể làm test dễ vỡ khi wording được cải thiện.

Nếu chỉ cần xác nhận ngoại lệ đúng loại, không cần assertion thêm về message. Nếu cần kiểm tra chính xác loại ngoại lệ và không chấp nhận lớp con, JUnit Jupiter có assertThrowsExactly. Hãy chọn mức chặt chẽ phù hợp với hợp đồng.

Thông báo assertion nên phân biệt rõ lỗi đầu vào với lỗi kỹ thuật. Ví dụ, số lượng không hợp lệ là lỗi nghiệp vụ/đầu vào có thể dự đoán; lỗi kết nối cơ sở dữ liệu là lỗi hạ tầng. Trộn hai loại này trong cùng một message khiến người vận hành khó xác định cách xử lý.

## 8. So sánh đối tượng và cấu trúc dữ liệu

Khi kiểm tra một đối tượng có nhiều thuộc tính, chỉ báo “objects differ” có thể chưa đủ. Có thể dùng assertAll để nêu từng thuộc tính quan trọng:

~~~java
assertAll(
    "Thông tin đơn hàng đã xác nhận",
    () -> assertEquals(
        OrderStatus.CONFIRMED,
        actual.status(),
        "Trạng thái đơn hàng phải là CONFIRMED"
    ),
    () -> assertEquals(
        2,
        actual.lines().size(),
        "Đơn hàng phải có hai dòng hàng"
    ),
    () -> assertEquals(
        new BigDecimal("320000"),
        actual.total(),
        "Tổng tiền đơn hàng không đúng"
    )
);
~~~

Cách này cho biết trường nào sai. Nếu lớp dữ liệu có equals được triển khai đúng theo hợp đồng, có thể dùng assertEquals cho toàn đối tượng và bổ sung message có ngữ cảnh.

Với collection, cần xác định thứ tự có phải một phần của hợp đồng hay không:

- Nếu thứ tự quan trọng, dùng assertion kiểm tra thứ tự như assertIterableEquals.
- Nếu thứ tự không quan trọng, so sánh theo tập hợp hoặc chuẩn hóa dữ liệu theo cách phù hợp.
- Nếu chỉ quan tâm phần tử có tồn tại, kiểm tra sự hiện diện và giải thích phần tử cần có.

Không dùng assertion phụ thuộc thứ tự khi nghiệp vụ không bảo đảm thứ tự. Ngược lại, nếu thứ tự ưu tiên hoặc thứ tự xử lý là yêu cầu, test phải kiểm tra điều đó rõ ràng.

Ví dụ:

~~~java
assertIterableEquals(
    List.of("A", "B", "C"),
    actualCodes,
    "Mã sản phẩm phải giữ đúng thứ tự ưu tiên"
);
~~~

Với BigDecimal, hãy thống nhất quy tắc scale. equals so sánh cả giá trị và scale, nên 10.0 và 10.00 không bằng nhau theo equals. Nếu nghiệp vụ chỉ quan tâm giá trị số, có thể dùng compareTo:

~~~java
assertEquals(
    0,
    actualAmount.compareTo(expectedAmount),
    "Giá trị tiền phải bằng số tiền mong đợi"
);
~~~

## 9. Thông báo thất bại cần tránh tiết lộ dữ liệu nhạy cảm

Message có thể xuất hiện trong log CI, báo cáo test, hệ thống quản lý lỗi hoặc artifact được chia sẻ. Vì vậy, chỉ đưa thông tin cần thiết để chẩn đoán.

Không đưa vào message:

- Mật khẩu, token, API key hoặc secret.
- Số thẻ thanh toán đầy đủ hoặc thông tin xác thực.
- Dữ liệu cá nhân không cần thiết để xác định lỗi.
- Nội dung phản hồi từ dịch vụ có thể chứa thông tin riêng tư.
- Toàn bộ đối tượng nếu đối tượng chứa nhiều trường nhạy cảm.

Thay vì in toàn bộ thông tin người dùng, hãy dùng mã test giả lập hoặc định danh đã được làm sạch. Nếu cần chẩn đoán dữ liệu nhạy cảm, dùng dữ liệu giả trong test và cơ chế log có kiểm soát ở môi trường phù hợp.

Thông báo tốt cần đủ ngữ cảnh để sửa lỗi nhưng không tạo thêm rủi ro khi được lưu hoặc chia sẻ.

## 10. Tránh message gây nhiễu hoặc làm test khó bảo trì

Các lỗi thường gặp:

**Message chỉ nói “test failed”.** Nội dung này không bổ sung thông tin nào so với trạng thái thất bại. Hãy nói quy tắc hoặc hậu điều kiện nào không được đáp ứng.

**Message lặp lại toàn bộ tên test.** Nếu tên test đã nói rõ bối cảnh, hãy dùng message để bổ sung thông tin còn thiếu như mã định danh test hoặc điều kiện biên.

**Message chứa expected được viết lại thủ công.** Assertion đã hiển thị expected/actual; không cần tự ghép lại cả hai vào message nếu kết quả báo cáo đã rõ. Hãy dùng message giải thích ý nghĩa nghiệp vụ.

**Message mô tả cách triển khai.** Ví dụ “phương thức calculateTotal gọi helper sai” có thể không phù hợp nếu test đang kiểm tra hợp đồng công khai. Nêu kết quả cần có, không gắn thông báo với tên phương thức nội bộ.

**Message quá dài.** Một đoạn log nhiều trang khiến chi tiết quan trọng bị chìm. Chỉ hiển thị đầu vào hoặc trạng thái liên quan trực tiếp.

**Message phụ thuộc vào nội dung thay đổi thường xuyên.** Không kiểm tra hoặc hiển thị timestamp, thứ tự ngẫu nhiên hay dữ liệu môi trường nếu chúng không cần thiết cho hành vi. Kiểm thử nên kiểm soát đồng hồ, ID hoặc nguồn dữ liệu khi có thể.

**Message che mất nguyên nhân thật.** Không bắt lỗi rồi ném một AssertionError chung chung nếu có thể để JUnit hiển thị assertion cụ thể và stack trace gốc.

## 11. Dùng test thất bại để phân biệt lỗi hành vi và lỗi môi trường

Không phải mọi lần chạy đỏ đều cho biết mã sản xuất sai. Hãy đọc loại lỗi và vị trí xảy ra:

| Dấu hiệu trong báo cáo | Ý nghĩa có thể có | Hướng điều tra |
|---|---|---|
| Expected và actual khác nhau | Assertion đã chạy, hành vi có thể sai | Kiểm tra đầu vào, quy tắc và implementation |
| Test không được phát hiện | Test runner không tìm thấy ca | Kiểm tra tên lớp, annotation, source set và cấu hình |
| NoClassDefFoundError hoặc lỗi tải dependency | Môi trường hoặc classpath không đúng | Kiểm tra JDK, dependency và build tool |
| Test bị skipped | Test bị vô hiệu hóa hoặc assumption không thỏa | Xem lý do bỏ qua |
| Timeout | Hành vi quá chậm, deadlock hoặc phụ thuộc không phản hồi | Kiểm tra thời gian, đồng bộ và test double |
| NullPointerException trong Arrange | Dữ liệu test hoặc setup chưa hợp lệ | Kiểm tra fixture và tiền điều kiện |
| Assertion về trạng thái phụ thất bại | Tác động phụ hoặc hậu điều kiện chưa đúng | Kiểm tra toàn bộ trạng thái sau hành động |

Tên test, message assertion và stack trace bổ sung cho nhau. Đừng chỉ đọc dòng cuối của báo cáo; hãy xem assertion đầu tiên thất bại, các lỗi được gom trong assertAll và nguyên nhân gốc nếu có.

Trong Red–Green–Refactor, Red có ý nghĩa khi test được thực thi và thất bại vì hành vi chưa được đáp ứng. Lỗi cấu hình JDK, dependency hoặc test discovery phải được xử lý trước khi coi đó là bằng chứng Red.

## 12. Ví dụ hoàn chỉnh: chẩn đoán lỗi giữ hàng

Giả sử một kho có 8 đơn vị. Khi yêu cầu giữ 3 đơn vị, hệ thống phải chấp nhận, số lượng khả dụng còn 5 và ghi nhận lượt giữ. Test có thể viết như sau:

~~~java
@Test
@DisplayName("Giữ hàng thành công làm giảm tồn kho và ghi nhận số lượng")
void reservationUpdatesAvailableStockAndReservationRecord() {
    // Arrange
    Stock stock = new Stock(8);

    // Act
    boolean accepted = stock.reserve(3);

    // Assert
    assertAll(
        "Kết quả giữ 3 đơn vị từ kho có 8 đơn vị",
        () -> assertTrue(
            accepted,
            "Yêu cầu giữ 3 đơn vị khi còn đủ hàng phải được chấp nhận"
        ),
        () -> assertEquals(
            5,
            stock.available(),
            "Tồn kho khả dụng phải còn 5 sau khi giữ 3 đơn vị"
        ),
        () -> assertEquals(
            List.of(3),
            stock.reservations(),
            "Danh sách lượt giữ phải ghi nhận đúng số lượng 3"
        )
    );
}
~~~

Giả sử implementation có lỗi: phương thức reserve trả về true nhưng quên giảm số lượng khả dụng. Báo cáo sẽ chỉ ra assertion về available thất bại, còn assertion về accepted và reservations có thể vẫn đạt. Nhờ assertAll, lập trình viên nhìn thấy nhiều hậu điều kiện trong cùng một lần chạy và khoanh vùng phần cập nhật tồn kho.

Nếu chỉ kiểm tra boolean accepted, test sẽ xanh dù trạng thái kho sai. Nếu message chỉ ghi “reservation failed”, người đọc phải tự tìm xem kết quả nào không đúng. Assertion cụ thể cùng message có ngữ cảnh giúp phát hiện lỗi nhanh hơn.

Sau khi sửa implementation, chạy lại test. Khi toàn bộ assertion đạt, có thể tiếp tục refactor nhưng vẫn giữ các hậu điều kiện được bảo vệ.

## 13. Quy trình thiết kế thông báo thất bại

Khi viết một test mới, hãy thực hiện theo trình tự:

1. Viết tên test mô tả hành vi và điều kiện quan trọng.
2. Xác định expected result từ yêu cầu hoặc hợp đồng đã thống nhất.
3. Gọi hành vi thực tế và lưu kết quả vào biến nếu điều đó giúp phần Assert dễ đọc.
4. Chọn assertion thể hiện trực tiếp điều kiện cần kiểm tra.
5. Thêm message chỉ khi expected/actual và tên test chưa đủ ngữ cảnh.
6. Với nhiều hậu điều kiện của cùng hành vi, cân nhắc assertAll.
7. Với nhiều bộ dữ liệu, hiển thị đầu vào trong tên parameterized test hoặc message.
8. Kiểm tra message không chứa secret hay dữ liệu cá nhân không cần thiết.
9. Chạy test và đọc báo cáo để xác nhận thông tin hiển thị hữu ích.
10. Nếu test đỏ, sửa nguyên nhân; không nới lỏng assertion hoặc đổi expected để che lỗi.

~~~mermaid
flowchart TD
    A["Xác định hành vi cần kiểm tra"] --> B["Đặt tên test theo hành vi"]
    B --> C["Chọn expected và assertion"]
    C --> D["Bổ sung ngữ cảnh cần thiết"]
    D --> E["Chạy test"]
    E --> F{"Test đạt?"}
    F -- "Có" --> G["Giữ test và tiếp tục"]
    F -- "Không" --> H["Đọc tên, message, expected/actual và stack trace"]
    H --> I{"Lỗi hành vi hay môi trường?"}
    I -- "Hành vi" --> J["Sửa implementation hoặc test theo hợp đồng"]
    I -- "Môi trường" --> K["Sửa cấu hình và chạy lại"]
    J --> E
    K --> E
~~~

## 14. Checklist rà soát thông báo thất bại

Trước khi hoàn thành test, hãy kiểm tra:

- [ ] Tên test mô tả hành vi và điều kiện có ý nghĩa.
- [ ] Assertion được chọn đúng với loại kết quả cần xác minh.
- [ ] Expected được truyền trước actual trong assertEquals.
- [ ] Expected được xác định độc lập với implementation.
- [ ] Message giải thích ý nghĩa nghiệp vụ khi cần thêm ngữ cảnh.
- [ ] Dữ liệu đầu vào quan trọng có thể nhận diện khi test chạy nhiều bộ dữ liệu.
- [ ] Các hậu điều kiện liên quan được kiểm tra đầy đủ.
- [ ] assertAll chỉ gom các điều kiện cùng thuộc một hành vi.
- [ ] Kiểm tra ngoại lệ đúng loại và chỉ kiểm tra message ngoại lệ khi cần.
- [ ] So sánh collection và BigDecimal phù hợp với hợp đồng.
- [ ] Message không chứa secret hoặc dữ liệu cá nhân không cần thiết.
- [ ] Thông báo ngắn, không lặp tên test hoặc expected/actual một cách dư thừa.
- [ ] Khi test đỏ, báo cáo chỉ ra assertion và vị trí cần điều tra.

Một bộ test tốt không chỉ chuyển giữa Red và Green; nó còn giải thích được vì sao một hành vi chưa đạt. Hãy kết hợp tên test rõ, assertion đúng, expected/actual dễ đọc và message có ngữ cảnh vừa đủ. Khi test thất bại, thông tin đó sẽ giúp lập trình viên nhanh chóng phân biệt lỗi nghiệp vụ, lỗi triển khai và lỗi môi trường, từ đó tiếp tục Red–Green–Refactor với phản hồi đáng tin cậy.

