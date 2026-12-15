# Ghi thêm ý tưởng cần làm vào danh sách thay vì mở rộng bước Xanh tùy ý

Trong Test-Driven Development (TDD), bước Xanh (Green) có một mục tiêu rõ ràng: viết lượng mã sản phẩm nhỏ nhất để test vừa thất bại chuyển sang đạt. Khi đang thực hiện, người phát triển thường nhìn thấy nhiều cơ hội cải thiện hoặc tính năng có thể bổ sung. Một ý tưởng có thể hữu ích, nhưng nếu triển khai ngay trong bước Xanh, phạm vi thay đổi sẽ lớn dần, khó biết test nào đang dẫn dắt mã và khó xác định khi nào vòng TDD hoàn tất.

Hãy ghi những ý tưởng chưa thuộc hành vi đang được kiểm tra vào một danh sách công việc riêng. Sau đó tiếp tục hoàn thành test hiện tại bằng phần mã đủ dùng. Danh sách này giữ lại ý tưởng để nhóm xem xét và ưu tiên sau, đồng thời bảo vệ nhịp Red–Green–Refactor: mỗi vòng có một mục tiêu nhỏ, phản hồi nhanh và thay đổi có thể kiểm chứng.

Bài học thuộc mô-đun `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT`, trong chương **Bước Xanh**. Người học thực hành TDD với JUnit, test double, kiểm thử trường hợp biên và xử lý phụ thuộc để thay đổi mã an toàn. Trọng tâm ở đây là phân biệt phần cần làm để test hiện tại đạt với ý tưởng nên được ghi nhận cho một công việc khác.

## 1. Mục tiêu của bước Xanh

Sau khi viết một test ở bước Đỏ và xác nhận test thất bại vì hành vi chưa được triển khai, bước Xanh chỉ cần bổ sung phần mã đủ để test đó đạt. Mã có thể chưa phải thiết kế cuối cùng; việc làm rõ cấu trúc, loại bỏ lặp và cải thiện tên thường thuộc bước Refactor kế tiếp.

Ví dụ, yêu cầu hiện tại đã xác nhận rằng hàm tính tổng giỏ hàng phải cộng giá của từng dòng hàng theo số lượng. Test đầu tiên có thể kiểm tra một dòng hàng:

```java
@Test
void returnsLineTotal_whenCartContainsOneItem() {
    Cart cart = cartWithItem("BOOK-01", 2, 50_000);

    int total = cart.subtotal();

    assertEquals(100_000, total);
}
```

Một cách cài đặt tối thiểu có thể đáp ứng hành vi này:

```java
public int subtotal() {
    return items.stream()
            .mapToInt(item -> item.unitPrice() * item.quantity())
            .sum();
}
```

Nếu test chỉ yêu cầu tính tổng dòng hàng, không cần đồng thời xây dựng hệ thống mã giảm giá, tính thuế theo địa phương, quy đổi tiền tệ, chương trình thành viên và giao diện quản lý khuyến mãi. Những việc đó có thể là ý tưởng tốt, nhưng chúng cần yêu cầu, test và thứ tự ưu tiên riêng.

“Mã tối thiểu” không có nghĩa là viết mã cẩu thả hoặc bỏ qua điều kiện bắt buộc. Mã phải đáp ứng đầy đủ hợp đồng của test hiện tại, giữ các bất biến đã được xác nhận và tuân theo quy tắc chất lượng của dự án. Chỉ nên trì hoãn phần không cần thiết cho hành vi đang làm.

## 2. Phân biệt công việc hiện tại và ý tưởng phát sinh

Khi một ý tưởng xuất hiện, trước hết xác định nó thuộc loại nào. Phân loại đúng giúp quyết định nên thực hiện ngay, ghi vào danh sách hay dừng lại để làm rõ yêu cầu.

| Loại phát hiện | Dấu hiệu | Cách xử lý |
|---|---|---|
| Điều kiện để test hiện tại đạt | Test đang đỏ vì hành vi được yêu cầu chưa có hoặc chưa đúng | Bổ sung vào phạm vi bước Xanh hiện tại |
| Bất biến hoặc yêu cầu đã xác nhận bị vi phạm | Mã hiện tại gây lỗi cho hành vi được bảo vệ hoặc làm hỏng dữ liệu | Sửa trong phạm vi cần thiết; bổ sung test nếu thiếu bằng chứng |
| Trường hợp của yêu cầu hiện tại chưa được kiểm tra | Tiêu chí chấp nhận đã nêu nhưng test list chưa có mục tương ứng | Ghi nhận và quyết định bổ sung test vào chuỗi công việc hiện tại |
| Tính năng hoặc cải tiến mới | Có giá trị nhưng không cần để hoàn thành test đang làm | Ghi vào backlog hoặc danh sách ý tưởng |
| Cải thiện cấu trúc nội bộ | Làm mã dễ hiểu, dễ thay đổi hơn mà không đổi hành vi | Thực hiện trong bước Refactor có kiểm soát |
| Câu hỏi nghiệp vụ chưa được trả lời | Chưa rõ kết quả mong đợi hoặc điều kiện áp dụng | Ghi câu hỏi và xin xác nhận; không tự chọn hành vi |

Một ý tưởng không tự động trở thành yêu cầu chỉ vì người phát triển có thể nhìn thấy cách triển khai. Nếu chưa rõ nó có thuộc phạm vi hiện tại hay không, hãy ghi nhận câu hỏi và nguồn cần xác nhận. Không mở rộng mã dựa trên giả định chưa được phê duyệt.

## 3. Vì sao nên ghi ý tưởng vào danh sách?

Ghi nhận riêng giúp giữ lại thông tin mà không làm gián đoạn vòng TDD:

- **Giữ phạm vi nhỏ:** thay đổi chỉ phục vụ hành vi đang được kiểm tra, nên dễ xem xét và dễ hoàn tất.
- **Giữ phản hồi nhanh:** test liên quan chạy nhanh hơn khi không phải dựng thêm nhiều thành phần ngoài phạm vi.
- **Dễ chẩn đoán:** khi test thất bại, nguyên nhân thường gắn với một quy tắc cụ thể thay vì một loạt thay đổi không liên quan.
- **Dễ ưu tiên:** nhóm có thể so sánh giá trị, rủi ro, chi phí và phụ thuộc của ý tưởng trước khi đầu tư.
- **Không mất ý tưởng:** người phát triển có thể ghi lại bối cảnh và lợi ích ngay khi phát hiện, rồi quay lại nhiệm vụ đang làm.
- **Dễ truy vết:** ý tưởng có thể liên kết với yêu cầu, test, phản hồi người dùng hoặc vấn đề kỹ thuật đã phát hiện.

Nếu mọi ý tưởng đều được triển khai ngay, một test nhỏ có thể kéo theo nhiều thay đổi chưa được kiểm tra riêng. Khi đó, khó phân biệt đâu là điều kiện bắt buộc, đâu là tiện ích bổ sung và đâu là quyết định thiết kế có thể thay đổi.

## 4. Ví dụ: tính tổng giỏ hàng và ý tưởng mã giảm giá

Giả sử yêu cầu đã xác nhận hiện tại chỉ nói: “Tổng tiền hàng bằng tổng giá từng sản phẩm nhân với số lượng tương ứng”. Test đang làm kiểm tra một giỏ hàng có hai sản phẩm:

```java
@Test
void sumsLineTotals_whenCartContainsMultipleItems() {
    Cart cart = new Cart(List.of(
            new CartItem("BOOK-01", 2, 50_000),
            new CartItem("PEN-02", 3, 10_000)
    ));

    assertEquals(130_000, cart.subtotal());
}
```

Để test đạt, mã cần cộng các tổng dòng hàng. Trong lúc viết, người phát triển nhận ra khách hàng có thể muốn nhập mã giảm giá, áp dụng thuế hoặc miễn phí vận chuyển. Các ý tưởng này không phải điều kiện để tính `subtotal()` theo yêu cầu hiện tại.

Ta có thể ghi chúng vào danh sách công việc:

| Ý tưởng | Lợi ích dự kiến | Thông tin cần làm rõ |
|---|---|---|
| Áp dụng mã giảm giá theo phần trăm | Hỗ trợ chiến dịch khuyến mãi | Mã có thời hạn, giới hạn số lần và điều kiện đơn hàng nào? |
| Tính thuế theo địa chỉ giao hàng | Hiển thị tổng tiền phải trả chính xác | Nguồn thuế, cách làm tròn và trách nhiệm tính thuế là gì? |
| Miễn phí vận chuyển theo giá trị đơn | Khuyến khích đơn hàng lớn | Ngưỡng áp dụng tính trước hay sau giảm giá? |

Sau khi ghi ý tưởng, tiếp tục hoàn thành test tổng tiền hàng. Nếu một trong các tính năng mới được chủ sản phẩm đưa vào phạm vi, nó sẽ có yêu cầu và test riêng. Ví dụ, mã giảm giá có thể cần các test cho mã hợp lệ, mã hết hạn, đơn không đạt mức tối thiểu và mã đã sử dụng. Mỗi test sẽ dẫn dắt một thay đổi nhỏ ở các vòng TDD tiếp theo.

## 5. Cách ghi một ý tưởng đủ để nhóm xử lý sau

Một dòng ghi chú như “làm khuyến mãi” thường không đủ để người khác hiểu vì sao ý tưởng xuất hiện hoặc cần quyết định gì. Hãy ghi những thông tin ngắn gọn sau:

| Trường | Nội dung |
|---|---|
| Tiêu đề | Mô tả hành động hoặc vấn đề bằng câu ngắn |
| Bối cảnh | Test, yêu cầu hoặc tình huống khiến ý tưởng xuất hiện |
| Giá trị | Người dùng, hệ thống hoặc nhóm phát triển được lợi gì |
| Loại | Tính năng mới, cải tiến, kỹ thuật, lỗi hoặc câu hỏi cần xác nhận |
| Phạm vi dự kiến | Thành phần hoặc luồng có thể bị ảnh hưởng |
| Điều chưa rõ | Quy tắc, dữ liệu, phụ thuộc hoặc quyết định cần làm rõ |
| Liên kết | Issue, test, yêu cầu, phản hồi hoặc tài liệu liên quan |
| Trạng thái | Mới ghi nhận, cần xác nhận, đã ưu tiên, đang làm, hoàn thành hoặc bị loại bỏ |

Ví dụ một mục có thể được ghi như sau:

```text
Tiêu đề: Hỗ trợ mã giảm giá theo phần trăm
Bối cảnh: Phát hiện khi triển khai test tính subtotal của giỏ hàng
Giá trị: Cho phép chạy các chương trình khuyến mãi theo chiến dịch
Loại: Tính năng mới
Phạm vi dự kiến: Cart pricing / checkout
Điều cần làm rõ: Mã có thời hạn và mức giảm tối đa hay không?
Liên kết: Test sumsLineTotals_whenCartContainsMultipleItems
Trạng thái: Cần xác nhận với chủ sản phẩm
```

Ghi liên kết với test hiện tại để người đọc biết ý tưởng xuất phát từ đâu. Liên kết đó không có nghĩa test hiện tại phải kiểm tra tính năng mới.

## 6. Quy trình xử lý khi ý tưởng xuất hiện giữa bước Xanh

Có thể áp dụng trình tự ngắn sau:

1. **Tạm dừng và xác định phạm vi:** hỏi liệu ý tưởng có cần thiết để test hiện tại đạt theo tiêu chí chấp nhận hay không.
2. **Kiểm tra căn cứ:** xem ý tưởng có phải yêu cầu đã xác nhận, bất biến hiện có hoặc lỗi đang làm sai hành vi được bảo vệ không.
3. **Ghi nhận:** nếu là tính năng hoặc cải tiến ngoài phạm vi, ghi tiêu đề, bối cảnh, lợi ích và câu hỏi còn mở vào danh sách phù hợp.
4. **Quay lại test hiện tại:** chỉ viết phần mã cần thiết để test đỏ chuyển sang xanh, giữ các hành vi đã có.
5. **Chạy test liên quan:** xác nhận test mới đạt và các test hiện có vẫn đạt.
6. **Chuyển sang Refactor:** khi test xanh, cải thiện cấu trúc nếu cần mà không thêm hành vi mới.
7. **Xem xét ý tưởng sau:** nhóm đánh giá và ưu tiên theo quy trình quản lý công việc, rồi tạo test riêng khi ý tưởng được chấp nhận.

Nếu khi phân tích lại phát hiện ý tưởng thực ra là một tiêu chí chấp nhận đã được thống nhất, không nên bỏ qua chỉ để giữ thay đổi nhỏ. Hãy cập nhật test list và chia thành các vòng nhỏ phù hợp. Mục tiêu là kiểm soát phạm vi, không phải cố tình bỏ thiếu yêu cầu.

## 7. Khi nào cần bổ sung ngay thay vì chỉ ghi vào danh sách?

Có những phát hiện cần được xử lý trong công việc hiện tại:

- **Test mới đang kiểm tra một phần của cùng quy tắc:** nếu dữ liệu đầu vào của test hiện tại cho thấy logic tối thiểu cần xử lý nhiều trường hợp đã được đặc tả, hãy đáp ứng hợp đồng đó. Không được làm test xanh bằng cách bỏ qua điều kiện bắt buộc.
- **Một test hiện có bị phá vỡ:** nếu thay đổi làm mất hành vi đã được xác nhận, sửa hồi quy trước khi tiếp tục.
- **Có lỗi làm sai dữ liệu hoặc vi phạm bất biến:** đánh giá mức độ ảnh hưởng và xử lý theo quy trình sửa lỗi của nhóm.
- **Có yêu cầu bắt buộc về bảo mật hoặc an toàn:** làm rõ và đáp ứng yêu cầu có thẩm quyền trước khi hoàn tất hoặc phát hành hành vi liên quan.
- **Một phụ thuộc không thể kiểm soát khiến test không đáng tin cậy:** có thể cần đưa phụ thuộc qua interface hoặc sử dụng test double phù hợp để kiểm tra hành vi hiện tại.

Ngược lại, ý tưởng về tính năng mới, tối ưu chưa có tiêu chí, hỗ trợ thêm định dạng hoặc cải tiến giao diện thường có thể ghi lại để ưu tiên sau nếu không ảnh hưởng đến yêu cầu đang thực hiện. Nếu chưa phân biệt được, tạo một câu hỏi mở thay vì tự quyết định.

## 8. Giữ test list và backlog nhất quán

Test list mô tả các hành vi cần kiểm chứng cho yêu cầu; backlog hoặc danh sách ý tưởng quản lý công việc có thể được thực hiện trong tương lai. Hai danh sách có liên hệ nhưng mục đích khác nhau:

| Nội dung | Test list | Backlog / danh sách ý tưởng |
|---|---|---|
| Mục tiêu | Mô tả hành vi và trường hợp cần kiểm tra | Theo dõi cơ hội, tính năng, cải tiến và công việc cần ưu tiên |
| Mức chi tiết | Điều kiện, hành động, kết quả mong đợi | Bối cảnh, giá trị, phạm vi, câu hỏi và liên kết |
| Khi sử dụng | Chọn test cho vòng TDD | Lập kế hoạch và quyết định công việc tiếp theo |
| Trạng thái hoàn thành | Có test và bằng chứng kiểm tra đạt | Công việc đã được triển khai và xác nhận theo tiêu chí riêng |

Khi ý tưởng được chấp nhận, chuyển nó thành yêu cầu hoặc mục test list cụ thể. Đừng chỉ chuyển nguyên một ghi chú mơ hồ sang test. Làm rõ tiêu chí chấp nhận, xác định đầu vào và kết quả, sau đó viết test thất bại để bắt đầu vòng TDD mới.

Nếu ý tưởng bị loại bỏ hoặc không còn giá trị, ghi trạng thái và lý do để tránh được đề xuất lại mà không có bối cảnh. Nếu ý tưởng được thay thế bằng giải pháp khác, liên kết mục cũ với quyết định mới.

## 9. Tránh biến danh sách ý tưởng thành nơi chứa mọi thứ

Ghi nhận ý tưởng có ích khi danh sách vẫn đủ rõ để nhóm xem xét. Một số thực hành giúp danh sách dễ quản lý:

- Gộp các ghi chú trùng lặp vào một mục có liên kết đến nguồn phát hiện.
- Viết tiêu đề theo kết quả mong muốn, tránh câu quá chung như “cải thiện hệ thống”.
- Phân biệt ý tưởng đã có căn cứ với giả định cần xác nhận.
- Không tạo một mục riêng cho mọi chi tiết triển khai nhỏ nếu chúng thuộc cùng một cải tiến.
- Ghi tác động và mức độ khẩn cấp khi ý tưởng liên quan đến lỗi hoặc rủi ro.
- Định kỳ xem xét, ưu tiên, hoãn hoặc loại bỏ các mục không còn phù hợp.
- Không dùng backlog để né tránh một lỗi đang làm test hiện tại hoặc test cũ thất bại.

Danh sách công việc không thay thế trao đổi với chủ sản phẩm. Nếu ý tưởng thay đổi hành vi người dùng, dữ liệu hoặc chính sách nghiệp vụ, cần có quyết định phù hợp trước khi chuyển nó thành tiêu chí kiểm thử.

## 10. Liên hệ với Red–Green–Refactor

Việc ghi ý tưởng ngoài phạm vi giúp từng vòng TDD có một đường đi rõ ràng:

1. **Red:** chọn một hành vi đã được xác nhận và viết test thất bại.
2. **Green:** triển khai phần mã tối thiểu để test hiện tại đạt. Ghi lại các ý tưởng bổ sung nếu chúng không phải điều kiện của hành vi này.
3. **Refactor:** cải thiện cấu trúc và khả năng bảo trì mà không thay đổi kết quả được test bảo vệ.
4. **Chọn vòng tiếp theo:** quay lại test list hoặc backlog, ưu tiên một hành vi khác và bắt đầu bằng test mới.

Nếu trong bước Xanh ta vừa thêm mã giảm giá, vừa tính thuế, vừa thay đổi cách lưu đơn, một test đỏ ban đầu có thể trở thành thay đổi lớn khó xem xét. Nếu tách các ý tưởng đó thành mục riêng, mỗi mục có thể được làm rõ, ưu tiên và kiểm tra độc lập. Điều này cũng giúp test double chỉ mô phỏng những phụ thuộc cần cho hành vi đang làm, thay vì dựng toàn bộ hệ thống.

## 11. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Triển khai mọi ý tưởng vừa nghĩ ra | Bước Xanh phình to, khó review và khó chẩn đoán | Ghi ý tưởng ngoài phạm vi vào backlog |
| Hiểu “tối thiểu” là bỏ qua yêu cầu | Test đạt nhưng hành vi chưa đáp ứng đặc tả | Kiểm tra lại tiêu chí chấp nhận và bất biến liên quan |
| Ghi ý tưởng quá ngắn | Người khác không biết bối cảnh hoặc lợi ích | Thêm nguồn phát hiện, giá trị và câu hỏi cần giải đáp |
| Dùng backlog để trì hoãn sửa lỗi | Lỗi hiện tại tiếp tục ảnh hưởng người dùng hoặc dữ liệu | Phân loại lỗi và xử lý theo mức độ ảnh hưởng |
| Không cập nhật test list sau khi ý tưởng được chấp nhận | Công việc mới không có hành vi kiểm chứng rõ ràng | Chuyển thành tiêu chí chấp nhận và test riêng |
| Đưa cải tiến cấu trúc vào bước Xanh | Khó tách thay đổi hành vi khỏi thay đổi thiết kế | Hoàn thành test rồi refactor trong bước riêng |
| Không xem xét lại ý tưởng | Backlog đầy mục cũ hoặc trùng lặp | Định kỳ ưu tiên, gộp, hoãn hoặc loại bỏ |

## 12. Checklist trước khi kết thúc bước Xanh

- [ ] Test hiện tại đã chuyển từ thất bại có ý nghĩa sang đạt.
- [ ] Mã mới đáp ứng đầy đủ hành vi được xác nhận trong test và tiêu chí chấp nhận.
- [ ] Thay đổi chỉ bao gồm phần cần thiết cho hành vi đang làm.
- [ ] Các test liên quan và test hồi quy đã được chạy.
- [ ] Ý tưởng ngoài phạm vi đã được ghi với bối cảnh, giá trị và thông tin cần làm rõ.
- [ ] Lỗi hoặc bất biến hiện có bị ảnh hưởng đã được phân loại và xử lý phù hợp.
- [ ] Không biến giả định nghiệp vụ thành hành vi sản phẩm khi chưa được xác nhận.
- [ ] Có thể chuyển sang Refactor mà vẫn biết rõ test nào đang bảo vệ hành vi nào.

Ghi thêm ý tưởng vào danh sách giúp nhóm bảo toàn những phát hiện hữu ích mà không làm bước Xanh mất mục tiêu. Khi mã chỉ phục vụ hành vi đang được kiểm tra, test cung cấp phản hồi rõ ràng, review dễ tập trung và bước Refactor có thể cải thiện thiết kế trên một nền tảng đã xanh. Các ý tưởng khác vẫn được lưu lại để nhóm xem xét và triển khai bằng những vòng TDD riêng khi phù hợp.
