# Ghi lại phiên Đỏ–Xanh–Tái cấu trúc để phản tư cách chọn bước

Một phiên Test-Driven Development (TDD) tạo ra nhiều quyết định nhỏ: chọn hành vi nào cần kiểm tra trước, chọn test ở tầng nào, quyết định khi nào một thất bại thực sự là Red, viết phần mã tối thiểu nào để đạt Green và nhận ra lúc nào nên dừng để Refactor. Nếu chỉ nhìn vào commit cuối cùng, nhóm thường thấy mã và test đã thay đổi nhưng không hiểu vì sao người phát triển chọn bước đó.

Ghi lại phiên Đỏ–Xanh–Tái cấu trúc giúp biến các quyết định ấy thành bằng chứng để cả nhóm cùng học. Nhật ký tốt cho biết câu hỏi nào đang được giải quyết, test nào được chọn và vì sao, kết quả chạy test nói lên điều gì, lựa chọn tiếp theo dựa trên bằng chứng nào, và sau phiên làm việc nhóm sẽ thử cải thiện điều gì.

Mục tiêu không phải ghi lại từng phím bấm hoặc tạo hồ sơ giám sát cá nhân. Hãy ghi vừa đủ để một đồng nghiệp có thể hiểu đường đi từ yêu cầu đến hành vi được bảo vệ, phản biện quyết định kỹ thuật và tiếp tục công việc mà không phải đoán.

## 1. Vì sao nên ghi lại một phiên TDD?

Một phiên TDD thường diễn ra nhanh. Người viết mã có thể đổi hướng nhiều lần sau khi thấy một test thất bại, phát hiện giả định sai hoặc nhận ra một test ở tầng khác phù hợp hơn. Những thay đổi hướng đi đó là phần quan trọng của quá trình thiết kế.

Một bản ghi ngắn giúp nhóm:

- Hiểu vì sao test đầu tiên được chọn.
- Phân biệt Red có ý nghĩa với lỗi compile, setup hoặc môi trường.
- Biết phần mã nào được viết chỉ để đạt Green.
- Nhìn thấy lý do chọn bước tiếp theo thay vì thêm test theo thói quen.
- Nhận ra thời điểm Refactor và tiêu chí bảo toàn hành vi.
- Chuyển giao công việc giữa các thành viên hoặc giữa các phiên.
- Phát hiện mô hình quyết định lặp lại có thể cải thiện trong quy trình nhóm.
- Tạo ví dụ thực tế cho onboarding, review và coaching kỹ thuật.

Bản ghi cũng giúp phản tư sau phiên: test nào đã đem lại thông tin hữu ích, test nào được chọn quá rộng, giả định nào sai, và lần sau có thể rút ngắn vòng phản hồi ở đâu.

## 2. Ghi lại quyết định, không chép lại toàn bộ thao tác

Một nhật ký TDD hữu ích tập trung vào các điểm quyết định. Không cần ghi mọi lần đổi tên biến, mỗi lần chạy lệnh hoặc mọi dòng code được gõ. Hãy ghi lại thông tin làm thay đổi cách nhóm hiểu vấn đề hoặc chọn bước tiếp theo.

| Nên ghi | Vì sao có ích |
|---|---|
| Hành vi hoặc quy tắc đang cần làm rõ | Đặt phạm vi cho phiên |
| Câu hỏi chưa có lời giải | Giải thích vì sao cần test tiếp |
| Test được chọn và lý do chọn tầng đó | Làm rõ chiến lược phản hồi |
| Kết quả Red và nguyên nhân xác nhận | Chứng minh test đang phát hiện đúng thiếu sót |
| Phần mã tối thiểu đưa test đến Green | Giải thích thay đổi hành vi |
| Cơ hội Refactor và lý do thực hiện hoặc hoãn | Thể hiện quyết định thiết kế |
| Kết quả chạy lại sau Refactor | Bảo vệ hành vi |
| Điều còn chưa chắc chắn | Hỗ trợ bước tiếp theo |
| Bài học hoặc thử nghiệm cho lần sau | Chuyển kinh nghiệm thành cải tiến |

Không cần ghi:

- Toàn bộ lịch sử terminal nếu không liên quan đến quyết định.
- Mọi lần chạy test thành công giống hệt nhau.
- Bình luận cá nhân về tốc độ hoặc năng lực của thành viên.
- Dữ liệu khách hàng, token, mật khẩu hoặc nội dung nhạy cảm.
- Các chi tiết triển khai tạm thời không ảnh hưởng đến việc hiểu phiên.

Nếu có một lần chạy thất bại vì môi trường, ghi nguyên nhân và cách khôi phục ngắn gọn. Nếu một lần chạy làm thay đổi quyết định kỹ thuật, hãy ghi kết quả và hệ quả.

## 3. Cấu trúc của một phiên Red–Green–Refactor

Một phiên có thể bao gồm một hoặc nhiều vòng nhỏ. Mỗi vòng nên có một hành vi cụ thể và bằng chứng riêng.

### Red: câu hỏi nào được chuyển thành test?

Ở bước Red, ghi:

- Hành vi mong đợi.
- Trạng thái ban đầu và đầu vào quan trọng.
- Test được chọn.
- Vì sao test ở tầng đó là cách nhanh nhất để kiểm tra giả định.
- Kết quả thực tế khi chạy trên mã hiện tại.
- Vì sao kết quả đó chứng minh thiếu hành vi cần thiết.

Điều quan trọng là xác nhận test thất bại vì đúng lý do. Một lỗi biên dịch, lỗi khởi tạo database hoặc timeout của runner không tự động là Red có ý nghĩa. Nếu test đỏ vì fixture sai, hãy sửa setup trước khi xem nó là bằng chứng về hành vi.

### Green: phần mã nào là tối thiểu?

Ở bước Green, ghi:

- Thay đổi nhỏ nhất đã làm.
- Vì sao thay đổi đó đáp ứng test.
- Các test liên quan đã chạy.
- Kết quả sau thay đổi.
- Rủi ro hoặc trường hợp chưa được bao phủ.

Green không phải giấy phép để thêm logic không cần thiết. Nếu test chỉ yêu cầu từ chối số lượng không hợp lệ, không cần xây cả hệ thống chính sách tồn kho tổng quát.

### Refactor: cấu trúc nào cần cải thiện?

Ở bước Refactor, ghi:

- Mùi thiết kế hoặc sự lặp lại đã quan sát.
- Thay đổi cấu trúc được chọn.
- Vì sao thay đổi làm mã dễ hiểu, dễ mở rộng hoặc giảm phụ thuộc.
- Bộ test nào được chạy lại.
- Bằng chứng cho thấy hành vi được giữ nguyên.

Nếu không có refactor cần thiết trong vòng đó, có thể ghi “không refactor; cấu trúc hiện tại đủ rõ cho phạm vi này” cùng lý do ngắn. Không cần tạo một thay đổi cấu trúc chỉ để hoàn thành đủ ba nhãn.

## 4. Ghi rõ lý do chọn bước tiếp theo

Một phần quan trọng của phản tư là ghi tại sao nhóm chọn một bước thay vì các lựa chọn khác. Điều này làm lộ cách nhóm suy nghĩ và giúp người đọc đánh giá quyết định dựa trên bối cảnh.

Ví dụ:

- Chọn unit test trước vì quy tắc tính toán thuần, không cần database.
- Chọn test ở cấp use case vì câu hỏi đang nằm ở thứ tự gọi hai cổng dịch vụ.
- Dùng fake repository vì cần kiểm tra trạng thái nhiều lần mà không cần SQL.
- Dùng mock gateway vì cần xác minh một lời gọi bên ngoài không xảy ra.
- Chưa viết acceptance test vì hành vi tích hợp đã có test ở luồng cấp cao và thay đổi hiện tại chỉ sửa một quy tắc domain.
- Chưa Refactor vì chưa có bằng chứng về cấu trúc lặp hoặc abstraction gây khó hiểu.
- Dừng để làm rõ yêu cầu vì hai ví dụ nghiệp vụ đang mâu thuẫn.

Có thể ghi một lựa chọn thay thế đã cân nhắc và lý do chưa chọn. Không cần liệt kê mọi phương án tưởng tượng; chỉ ghi lựa chọn thực sự có ảnh hưởng đến hướng đi.

## 5. Ví dụ xuyên suốt: sửa quy tắc giữ hàng

Giả sử ticket yêu cầu: số lượng giữ hàng phải lớn hơn 0 và không vượt số lượng khả dụng. Khi từ chối, tồn kho phải giữ nguyên.

Một phiên có thể bắt đầu bằng câu hỏi: “Hành vi nào đang chưa được bảo vệ?”. Người phát triển xem code và nhận thấy phương thức reserve chỉ kiểm tra số lượng yêu cầu lớn hơn tồn kho, nhưng chưa chặn số lượng âm.

### Vòng 1 — Red: tái hiện số lượng âm

**Hành vi cần bảo vệ:** yêu cầu giữ hàng có quantity nhỏ hơn hoặc bằng 0 phải bị từ chối; available không đổi.

**Lựa chọn test:** unit test cho Inventory vì quy tắc nằm trong đối tượng domain và không phụ thuộc database hay mạng.

**Test được thêm:**

~~~java
@Test
void rejectsNegativeQuantityWithoutChangingAvailableStock() {
    Inventory inventory = new Inventory(10);

    assertThrows(
        IllegalArgumentException.class,
        () -> inventory.reserve(-3)
    );

    assertEquals(10, inventory.available());
}
~~~

**Kết quả chạy:** test thất bại vì không có exception; số lượng khả dụng tăng từ 10 lên 13.

**Diễn giải:** đây là Red có ý nghĩa. Test đã chạy qua phương thức production và assertion phát hiện chính hành vi sai. Không phải lỗi setup hay compile.

**Lý do chọn bước này:** số lượng âm là điều kiện gây lỗi trực tiếp trong báo cáo. Chặn trường hợp này sẽ bảo vệ invariant mà không cần mở rộng sang transaction hoặc persistence.

### Vòng 1 — Green: thêm guard

Thay đổi tối thiểu là kiểm tra quantity trước khi trừ tồn kho:

~~~java
public void reserve(int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException(
            "Quantity must be positive"
        );
    }

    if (quantity > available) {
        throw new InsufficientStockException();
    }

    available -= quantity;
}
~~~

**Kết quả chạy:** test mới đạt. Các test giữ hàng hợp lệ và từ chối khi không đủ tồn kho cũng đạt.

**Lý do chọn bước tiếp theo:** guard đã xử lý cả số 0 và số âm. Cần xác nhận biên hợp lệ để chắc rằng điều kiện mới không vô tình cấm quantity bằng available.

### Vòng 2 — Red/Green: xác nhận biên hợp lệ

Test bổ sung:

~~~java
@Test
void canReserveExactlyAllAvailableStock() {
    Inventory inventory = new Inventory(10);

    inventory.reserve(10);

    assertEquals(0, inventory.available());
}
~~~

Test đạt ngay sau guard hiện tại. Đây là một test kiểm tra hợp đồng biên, dù không tạo Red trên implementation đã sửa. Nếu nhóm cần chứng minh test này phân biệt implementation cũ và mới, có thể chạy trên commit trước sửa hoặc xác minh bằng một thay đổi thử nghiệm riêng trong môi trường kiểm soát. Không nên cố ý làm hỏng nhánh làm việc chính chỉ để tạo một lần Red giả.

### Refactor: có cần thay đổi cấu trúc không?

Sau hai test, phương thức vẫn ngắn và thể hiện rõ thứ tự kiểm tra. Nhóm quyết định chưa tạo abstraction mới. Lý do: hiện chỉ có một nơi sở hữu quy tắc và chưa có sự lặp lại cần gom lại.

**Kết quả cuối phiên:** test hồi quy cho số lượng âm được giữ lại; test biên hợp lệ được thêm; các test liên quan đều đạt. Bước tiếp theo có thể là kiểm tra các caller khác có chuyển quantity đúng đơn vị hay không, nhưng việc đó nằm ngoài phạm vi của thay đổi hiện tại.

## 6. Mẫu nhật ký phiên TDD

Có thể dùng mẫu sau trong pull request, issue, tài liệu nhóm hoặc ghi chú của buổi pairing. Chỉ điền phần phù hợp; không bắt buộc mọi phiên phải có nhiều vòng.

~~~markdown
# Nhật ký phiên TDD

**Ngày / phiên:**
**Thành viên tham gia:**
**Issue / thay đổi:**
**Phạm vi:**

## Mục tiêu hành vi
- Hành vi cần bảo vệ:
- Điều kiện hoặc ví dụ quan trọng:
- Điều chưa rõ:

## Vòng 1

### Red
- Câu hỏi cần trả lời:
- Test được chọn:
- Vì sao chọn test/tầng này:
- Kết quả thực tế:
- Vì sao đây là Red đúng nguyên nhân:

### Green
- Thay đổi tối thiểu:
- Kết quả test:
- Hành vi lân cận đã kiểm tra:

### Refactor
- Vấn đề cấu trúc quan sát được:
- Thay đổi hoặc lý do chưa refactor:
- Test chạy lại:
- Kết quả:

## Vòng 2
- Lặp lại ba phần Red / Green / Refactor nếu cần.

## Quyết định đáng chú ý
- Lựa chọn đã cân nhắc:
- Lựa chọn được chọn:
- Lý do:
- Điều kiện có thể khiến nhóm đổi quyết định:

## Kết quả phiên
- Test mới hoặc test được điều chỉnh:
- Nhóm test đã chạy:
- Kết quả:
- Rủi ro hoặc câu hỏi còn mở:

## Phản tư
- Bằng chứng nào hữu ích nhất?
- Bước nào mất nhiều thời gian hoặc chưa tạo đủ thông tin?
- Có giả định nào đã được sửa?
- Lần sau nhóm muốn thử điều gì?
~~~

Mẫu là điểm bắt đầu. Với một bug nhỏ chỉ có một vòng, có thể ghi ngắn trong mô tả pull request. Với một buổi mob programming khám phá thiết kế, có thể ghi nhiều vòng và các giả thuyết đã loại bỏ.

## 7. Ghi một dòng cho mỗi quyết định quan trọng

Nếu mẫu đầy đủ quá dài cho công việc hằng ngày, dùng dạng decision log:

| Thời điểm | Câu hỏi | Bước được chọn | Bằng chứng | Bước tiếp theo |
|---|---|---|---|---|
| 09:10 | Quantity âm có làm thay đổi kho không? | Viết unit test | Red: kho tăng từ 10 lên 13 | Thêm guard |
| 09:18 | Guard có giữ biên hợp lệ không? | Test quantity bằng available | Green: kho còn 0 | Kiểm tra test lân cận |
| 09:25 | Có cần abstraction mới không? | Chưa refactor | Một nơi sở hữu quy tắc, code ngắn | Giữ cấu trúc |
| 09:30 | Thay đổi có an toàn không? | Chạy test lớp Inventory | Tất cả đạt | Hoàn tất phiên |

Bảng giúp nhóm nhìn thấy sự liên kết giữa câu hỏi, lựa chọn và bằng chứng. Nó cũng làm lộ những bước được chọn mà không có lý do hoặc kết quả kiểm tra.

## 8. Ghi nhận các lựa chọn chưa được chọn

Phản tư có ích khi nhóm ghi lại một vài lựa chọn thay thế thật sự đã cân nhắc. Điều này không phải để chứng minh một phương án luôn đúng, mà để lưu bối cảnh.

Ví dụ:

| Lựa chọn | Vì sao cân nhắc | Vì sao chưa chọn |
|---|---|---|
| Unit test Inventory | Quy tắc thuần, nhanh, dễ định vị | Được chọn |
| Integration test với database | Có thể kiểm tra tồn kho lưu trữ | Lỗi không nằm ở persistence |
| Mock repository | Có thể kiểm soát dữ liệu | Không cần collaborator trong test này |
| Refactor toàn bộ StockService | Có thể giảm lặp trong tương lai | Chưa có bằng chứng cần thay đổi rộng |

Khi bối cảnh thay đổi, phương án trước đó có thể trở thành lựa chọn phù hợp. Ví dụ, nếu bug xuất hiện do hai transaction cập nhật đồng thời, unit test đơn lẻ không đủ; khi đó cần integration test với database và cơ chế locking thực tế.

## 9. Ghi lại độ tin cậy của bằng chứng Red

Không phải mọi lần test thất bại đều có giá trị như nhau. Có thể dùng nhãn mô tả:

| Nhãn | Ý nghĩa | Ví dụ |
|---|---|---|
| Red — hành vi | Assertion phát hiện kết quả sai theo hợp đồng | Tổng tiền thực tế khác expected |
| Red — trạng thái | Trạng thái sau thao tác không đúng | Đơn hàng vẫn ở DRAFT sau submit hợp lệ |
| Red — tương tác | Một collaborator được gọi sai hoặc không được gọi | Gateway thanh toán bị gọi khi kho từ chối |
| Red — tích hợp | Hạ tầng thật không đáp ứng hợp đồng | Migration thiếu foreign key |
| Test setup failure | Test chưa đi đến hành vi cần kiểm tra | Fixture không tạo được entity |
| Infrastructure failure | Môi trường không sẵn sàng | Database container không khởi động |

Chỉ những failure phản ánh hành vi hoặc hợp đồng cần thay đổi mới là Red theo nghĩa TDD. Setup và infrastructure failure vẫn cần ghi nhận nhưng không nên dùng làm bằng chứng rằng test đã chứng minh thiếu sót trong mã.

Nếu test mới thất bại vì nhiều assertion, hãy xác định assertion nào là tín hiệu chính và sửa setup để giảm nhiễu.

## 10. Ghi lại quyết định chọn test ở tầng nào

Một câu hỏi thường gặp trong TDD là nên bắt đầu từ unit test, component test, integration test hay acceptance test. Nhật ký nên giải thích lựa chọn dựa trên ranh giới gây rủi ro.

| Tình huống | Lựa chọn thường phù hợp | Lý do nên ghi |
|---|---|---|
| Quy tắc thuần trong domain | Unit test | Phản hồi nhanh, không cần hạ tầng |
| Phối hợp nhiều collaborator | Test use case/component | Kiểm tra thứ tự và hợp đồng cộng tác |
| Constraint hoặc transaction database | Integration test | Cần database thật để xác minh |
| Schema giữa producer/consumer | Contract test | Kiểm tra khả năng tương thích |
| Luồng người dùng xuyên hệ thống | Acceptance/E2E chọn lọc | Xác minh hành vi từ góc nhìn người dùng |

Không cần ghi “chọn unit test vì nhanh” nếu tốc độ không phải lý do chính. Có thể lý do là test ở tầng này cô lập đúng invariant và dễ chẩn đoán. Nếu chọn integration test dù chậm, hãy ghi rủi ro khiến nó cần thiết.

## 11. Ghi lại điểm dừng giữa Green và Refactor

Một kỹ năng quan trọng là biết khi nào nên dừng thêm test, khi nào nên viết mã và khi nào nên refactor.

Nhật ký có thể ghi:

- Test hiện tại đã chứng minh điều gì?
- Còn trường hợp nào quan trọng chưa được bảo vệ?
- Phần mã vừa viết có chứa logic không cần thiết không?
- Có sự lặp lại hoặc abstraction gây khó hiểu nào đã xuất hiện?
- Refactor có làm thay đổi hành vi không?
- Nếu chưa refactor, điều gì cần xảy ra để xem xét lại?

Ví dụ:

**Quyết định:** chưa tách ReservationPolicy thành interface.

**Lý do:** hiện có một quy tắc đơn giản, chỉ một caller và không có biến thể chính sách. Tách interface lúc này làm tăng cấu trúc nhưng chưa giải quyết vấn đề quan sát được.

**Điều kiện xem xét lại:** khi có nhiều loại kho hoặc chính sách giữ hàng khác nhau.

Ghi điều kiện xem xét lại giúp tránh hai cực: refactor quá sớm hoặc để mã khó hiểu tồn tại mà không có lý do.

## 12. Pair programming: ghi lại suy nghĩ chung

Trong pair programming, hai người thường luân phiên vai trò driver và navigator. Nhật ký nên phản ánh quyết định chung, không phải đánh giá ai đưa ra ý tưởng.

Có thể ghi:

- Câu hỏi mà cặp đang giải quyết.
- Giả thuyết ban đầu.
- Bằng chứng khiến cặp thay đổi giả thuyết.
- Lý do chọn test hoặc thiết kế.
- Một điểm hai người bất đồng và cách kiểm chứng.
- Bài học kỹ thuật hoặc quy ước nhóm rút ra.

Ví dụ:

**Giả thuyết ban đầu:** lỗi nằm ở repository vì tồn kho sai sau khi lưu.

**Bằng chứng:** unit test đối tượng Inventory đã tái hiện lỗi trước khi repository được gọi.

**Điều chỉnh:** chuyển điểm điều tra về guard trong domain; chưa cần mở rộng integration test.

Việc ghi nhận cách bằng chứng làm thay đổi giả thuyết có giá trị hơn ghi ai đã đoán đúng đầu tiên.

## 13. Mob programming: ghi lại quyết định của cả nhóm

Trong mob programming, nhiều thành viên cùng giải quyết một vấn đề. Nhật ký có thể dùng cấu trúc tương tự pair programming nhưng thêm:

- Câu hỏi được cả nhóm thống nhất.
- Các phương án đã thảo luận.
- Bằng chứng dùng để chọn phương án.
- Quyết định cần giữ nhất quán trong nhóm.
- Chủ đề cần nghiên cứu thêm sau phiên.

Không cần chép lại toàn bộ cuộc trò chuyện. Người ghi có thể tóm tắt quyết định theo thời điểm. Nếu có bất đồng, hãy ghi vấn đề kỹ thuật và phép thử được chọn để giải quyết; tránh gán nhãn cá nhân.

## 14. Phản tư sau phiên bằng câu hỏi cụ thể

Sau phiên, dành vài phút trả lời một số câu hỏi:

### Về lựa chọn test

- Test đầu tiên có kiểm tra câu hỏi quan trọng nhất không?
- Tầng test có phù hợp với ranh giới gây lỗi không?
- Có dùng mock hoặc fake nhiều hơn mức cần thiết không?
- Có test rộng nào có thể được thay bằng test nhỏ dễ chẩn đoán hơn không?

### Về Red và Green

- Test đỏ vì đúng hành vi thiếu hay vì setup?
- Expected có độc lập với implementation không?
- Phần mã để đạt Green có thật sự tối thiểu không?
- Có thêm logic chưa được test dẫn dắt không?

### Về Refactor

- Có mùi thiết kế cụ thể nào đã được xử lý?
- Refactor có giữ nguyên hành vi quan sát được không?
- Có abstraction mới nào chưa có nhu cầu thực tế?
- Có thể cải thiện tên, cấu trúc hoặc fixture mà không làm tăng phức tạp không?

### Về phối hợp

- Các thành viên có cùng hiểu hợp đồng không?
- Quyết định nào cần chia sẻ với nhóm khác?
- Có kiến thức nào nên đưa vào coding guideline hoặc ví dụ onboarding?
- Lần sau nhóm muốn thử thay đổi nhỏ nào?

Không cần trả lời tất cả sau mỗi phiên. Chọn hai hoặc ba câu hỏi gắn với điều vừa xảy ra.

## 15. Biến phản tư thành cải tiến có thể thử

Một bản ghi chỉ có giá trị khi nhóm dùng nó để thay đổi cách làm hoặc xác nhận rằng cách hiện tại phù hợp.

Một hành động cải tiến tốt nên nhỏ và có thể quan sát. Ví dụ:

- Thêm một helper tạo fixture đơn hàng hợp lệ vì nhiều test đang lặp setup.
- Dùng Future có thể điều khiển thay cho sleep trong nhóm test async.
- Viết contract test cho một schema event thường gây lỗi tích hợp.
- Đưa quy tắc đặt tên test vào guideline vì test mới khó tìm.
- Thử chạy một nhóm unit test nhanh trước khi chạy integration suite.
- Thêm một ví dụ về kiểm tra state không đổi sau lệnh bị từ chối.

Tránh kết luận chung chung như “cần viết test tốt hơn”. Hãy chuyển nó thành hành động cụ thể: “Trong phiên tới, với lỗi callback, nhóm sẽ tạo hai Future chưa hoàn tất và hoàn tất theo thứ tự ngược để kiểm tra stale response”.

Có thể theo dõi hành động cải tiến trong retrospective hoặc issue nhóm. Không cần tạo ticket cho mọi nhận xét; chỉ theo dõi những thay đổi có chủ đích và tác động rõ.

## 16. Kết nối nhật ký với pull request và review

Không nhất thiết phải lưu một tài liệu riêng cho mọi phiên. Nhật ký có thể được rút gọn vào pull request nếu thay đổi đủ nhỏ.

Một mô tả pull request có thể gồm:

- **Hành vi:** điều gì được thêm hoặc sửa?
- **Regression test:** test nào tái hiện hoặc bảo vệ hành vi?
- **Red evidence:** test thất bại trên mã cũ vì lý do gì?
- **Implementation:** thay đổi tối thiểu nào làm test đạt?
- **Refactor:** có thay đổi cấu trúc nào sau Green?
- **Validation:** nhóm test nào đã chạy và kết quả?
- **Open questions:** điều gì chưa được xác minh?

Không cần đưa toàn bộ nhật ký nội bộ vào pull request. Hãy giữ phần mô tả reviewer cần để đánh giá kết quả; nhật ký chi tiết có thể ở nơi nhóm lưu ghi chú phiên nếu nó phục vụ học hỏi dài hạn.

Trong review, có thể hỏi:

- Test mới có tái hiện đúng lỗi hoặc hành vi mới không?
- Test đỏ có được xác minh trên mã trước sửa không?
- Có test nào kiểm tra chi tiết triển khai không cần thiết?
- Phần Green có vượt quá phạm vi?
- Refactor có giữ nguyên hành vi?
- Có quyết định nào cần ghi lại vì ảnh hưởng đến module khác?

## 17. Chọn mức độ chi tiết theo loại phiên

Không phải mọi phiên cần cùng một mẫu ghi chép.

| Loại phiên | Mức ghi chép phù hợp |
|---|---|
| Sửa lỗi nhỏ, một unit test | Một đoạn ngắn trong PR: hành vi, Red, Green, test chạy |
| Thêm quy tắc domain | Decision log cho các vòng test chính |
| Refactor lớn | Ghi characterization test, các bước chuyển đổi và bằng chứng |
| Pair programming | Tóm tắt giả thuyết, quyết định và bài học chung |
| Mob programming | Ghi câu hỏi nhóm, lựa chọn và hành động tiếp theo |
| Điều tra flaky test | Ghi môi trường, seed, thứ tự, đồng bộ và cách replay |
| Thay đổi hợp đồng giữa service | Ghi test contract, lựa chọn tương thích và rủi ro |

Mức chi tiết nên tương xứng với độ bất định, rủi ro và số người cần hiểu quyết định. Một ghi chú dài không tự động tốt hơn một ghi chú ngắn có bằng chứng rõ.

## 18. Bảo vệ quyền riêng tư và tạo môi trường phản tư an toàn

Nhật ký TDD nên phục vụ học hỏi của nhóm. Nếu dùng nó để chấm điểm cá nhân, đếm số lần Red hoặc so sánh tốc độ giữa lập trình viên, mọi người có thể tránh ghi lại thất bại và ngừng chia sẻ giả thuyết.

Các nguyên tắc nên thống nhất:

- Ghi quyết định kỹ thuật và bằng chứng, không xếp hạng thành viên.
- Xem Red là thông tin bình thường trong quá trình khám phá.
- Không dùng số lần test đỏ để đánh giá hiệu suất cá nhân.
- Không ghi dữ liệu khách hàng, bí mật hoặc token.
- Chia sẻ ghi chú với phạm vi phù hợp và tuân thủ chính sách nội bộ.
- Ghi bất đồng dưới dạng giả thuyết có thể kiểm chứng.
- Khuyến khích cập nhật bản ghi khi phát hiện giả định ban đầu sai.

Một phiên TDD có nhiều Red không nhất thiết kém hiệu quả. Có thể nhóm đang khám phá một domain phức tạp và mỗi test giúp thu hẹp thiết kế. Điều cần đánh giá là chất lượng thông tin và khả năng tiến đến hành vi đúng, không phải số vòng ít nhất.

## 19. Những anti-pattern trong ghi chép phiên TDD

**Chép toàn bộ terminal output.** Người đọc khó tìm quyết định quan trọng. Chỉ trích dẫn đoạn log cần thiết và liên kết artifact đầy đủ nếu cần.

**Chỉ ghi commit cuối.** Không biết test nào dẫn dắt thay đổi. Ghi một vài điểm Red/Green có ảnh hưởng đến hướng đi.

**Ghi Red nhưng không nói nguyên nhân.** Không phân biệt assertion fail với môi trường fail. Nêu expected, actual và lý do xác nhận.

**Ghi Green nhưng không liệt kê test đã chạy.** Reviewer không biết phạm vi xác minh. Ghi nhóm test và kết quả.

**Luôn ghi “Refactor thành công” dù không thay đổi gì.** Ghi rõ không refactor và lý do; không cần tạo thay đổi giả.

**Biến nhật ký thành báo cáo cá nhân.** Thành viên sẽ né tránh ghi sai lầm. Tập trung vào quyết định và bài học chung.

**Ghi quá dài và lặp lại.** Nhật ký trở thành gánh nặng. Dùng mẫu ngắn, chỉ mở rộng khi có bất định hoặc rủi ro.

**Không có bước hành động sau phản tư.** Bài học không chuyển thành thay đổi. Chọn một thử nghiệm nhỏ cho phiên tiếp theo.

**Ghi lựa chọn mà không có bằng chứng.** “Cách này tốt hơn” không giải thích được quyết định. Nêu test, dữ liệu hoặc rủi ro làm căn cứ.

## 20. Quy trình ghi chép trong một buổi làm việc

Một quy trình nhẹ có thể áp dụng:

1. **Mở phiên:** ghi issue, hành vi cần thay đổi và câu hỏi lớn nhất.
2. **Chọn test đầu tiên:** ghi test và lý do chọn tầng đó.
3. **Quan sát Red:** ghi expected, actual và nguyên nhân thất bại.
4. **Chọn bước tiếp:** ghi phần mã tối thiểu hoặc test kế tiếp dựa trên bằng chứng.
5. **Đạt Green:** ghi test đã chạy và kết quả.
6. **Đánh giá Refactor:** nêu mùi thiết kế và thay đổi hoặc lý do chưa thay đổi.
7. **Xác minh:** chạy lại các test cần thiết sau refactor.
8. **Kết phiên:** ghi điều còn mở và một bài học hoặc hành động nhỏ.
9. **Chia sẻ:** đưa phần cần thiết vào PR, issue hoặc nơi nhóm lưu quyết định.

~~~mermaid
flowchart TD
    A["Mục tiêu và câu hỏi của phiên"] --> B["Chọn test và ghi lý do"]
    B --> C["Red: ghi expected, actual, nguyên nhân"]
    C --> D["Chọn thay đổi tối thiểu"]
    D --> E["Green: ghi test và kết quả"]
    E --> F{"Có vấn đề cấu trúc đáng xử lý?"}
    F -- "Có" --> G["Refactor và chạy lại test"]
    F -- "Không" --> H["Ghi lý do chưa refactor"]
    G --> I["Ghi bằng chứng bảo toàn hành vi"]
    H --> J["Phản tư lựa chọn và bài học"]
    I --> J
    J --> K["Chọn một cải tiến có thể thử"]
~~~

## 21. Checklist nhật ký phiên TDD

Trước khi kết thúc phiên, hãy kiểm tra:

- [ ] Mục tiêu hành vi và phạm vi đã rõ.
- [ ] Câu hỏi quan trọng nhất đã được ghi.
- [ ] Test được chọn có lý do và đúng tầng.
- [ ] Kết quả Red có expected, actual và nguyên nhân.
- [ ] Failure do setup hoặc môi trường được phân loại riêng.
- [ ] Thay đổi Green được mô tả đủ để hiểu phạm vi.
- [ ] Các test liên quan đã chạy và có kết quả.
- [ ] Quyết định Refactor hoặc chưa Refactor có lý do.
- [ ] Hành vi được xác minh lại sau Refactor.
- [ ] Lựa chọn thay thế quan trọng được ghi khi cần.
- [ ] Câu hỏi chưa giải quyết và rủi ro còn lại được nêu.
- [ ] Có ít nhất một nhận xét phản tư cụ thể.
- [ ] Hành động cải tiến, nếu có, nhỏ và có thể quan sát.
- [ ] Không có dữ liệu nhạy cảm hoặc nội dung đánh giá cá nhân.
- [ ] Phần cần thiết đã được đưa vào PR, issue hoặc ghi chú nhóm.

Ghi lại phiên Red–Green–Refactor giúp nhóm hiểu không chỉ mã đã thay đổi mà còn cách nhóm đi đến quyết định. Hãy ghi câu hỏi, test được chọn, bằng chứng Red, thay đổi Green và lý do Refactor; sau đó phản tư xem bước tiếp theo có thực sự được dẫn dắt bởi bằng chứng hay không. Nhật ký nên ngắn, trung thực và tập trung vào học hỏi chung. Khi được dùng đều đặn, nó giúp nhóm cải thiện cách chọn test, giảm những vòng lặp thiếu thông tin và xây dựng sự tự tin khi thay đổi mã.

